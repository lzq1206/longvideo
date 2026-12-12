"""Check access flags independently of recommendation and eligibility."""
import asyncio
import json
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / 'metadata/charging.json'


def read_cache():
    return json.loads(CACHE.read_text()) if CACHE.exists() else {}


def flag(item):
    value = item.get('is_upower_exclusive')
    if value in (True, False) and isinstance(value, (bool, int)):
        return bool(value)
    return None


def annotate(videos, cache):
    for v in videos:
        state = cache.get(v['bvid'])
        if state:
            v['charging'] = state[1]


async def lookup(index, total, limit):
    from bilibili_api import video
    cache = read_cache()
    videos = json.loads(Path('_site/data/videos.json').read_text())['videos']
    now = int(time.time())
    def due(bv):
        if bv not in cache:
            return 0
        checked, paid = cache[bv]
        return checked + (3 if paid else 30) * 86400
    targets = sorted((v['bvid'] for v in videos if due(v['bvid']) <= now), key=due)
    targets = targets[index::total][:limit or None]
    results = {}
    output = Path(f'flags-{index}.json')
    def save():
        output.write_text(json.dumps(results))
    save()
    failures = 0
    for n, bv in enumerate(targets, 1):
        try:
            item = await video.Video(bvid=bv).get_info()
            state = flag(item)
            if item.get('bvid') != bv or state is None:
                raise ValueError('missing access flag or mismatched BV')
            results[bv] = [int(time.time()), state]
            failures = 0
        except Exception as exc:
            failures += 1
            print(bv, str(exc)[:80])
            if failures >= 5 or any(k in str(exc) for k in ('-352', '429 Too Many')):
                break
        if n % 100 == 0:
            save()
            print(n, len(results), flush=True)
        await asyncio.sleep(0.6)
    save()
    print('待查', len(targets), '核实', len(results), '充电专属', sum(x[1] for x in results.values()))


def merge(files):
    cache = read_cache()
    for file in files:
        for bv, entry in json.loads(Path(file).read_text()).items():
            if entry[0] > cache.get(bv, [0])[0]:
                cache[bv] = entry
    CACHE.write_text('{\n' + ',\n'.join(f'  {json.dumps(k)}: {json.dumps(v)}'
                                         for k, v in sorted(cache.items())) + '\n}\n')
    print('累计核实', len(cache), '充电专属', sum(x[1] for x in cache.values()))


if __name__ == '__main__':
    if sys.argv[1] == 'merge':
        merge(sys.argv[2:])
    else:
        asyncio.run(lookup(*map(int, sys.argv[1:])))
