"""Read public submissions in publication order, including unselected short videos."""
import asyncio
import json
import sys
from pathlib import Path


def seconds(value):
    parts = str(value).split(':')
    if not 2 <= len(parts) <= 3 or not all(p.isdecimal() for p in parts):
        raise ValueError(f'invalid length {value}')
    total = 0
    for p in parts:
        total = total * 60 + int(p)
    if not total:
        raise ValueError('zero length')
    return total


async def scan(account, start, end, delay=1.4):
    posted = {}
    expected = None
    page = 1
    seen = set()
    while True:
        await asyncio.sleep(delay)
        response = await account.get_videos(pn=page, ps=30)
        count = int(response['page']['count'])
        rows = response['list']['vlist']
        if expected is not None and count != expected:
            raise ValueError('submission count changed')
        expected = count
        if not rows:
            raise ValueError(f'empty page {page}')
        before = len(seen)
        dates = []
        for row in rows:
            bv = row['bvid']
            ts = int(row['created'])
            if not bv or ts <= 0:
                raise ValueError('invalid submission')
            dates.append(ts)
            seen.add(bv)
            if start <= ts < end and bv not in posted:
                posted[bv] = seconds(row['length'])
        # Require a whole page before the window, not just an older pinned post.
        if max(dates) < start or len(seen) == expected:
            break
        if len(seen) == before or page * 30 >= expected or len(rows) < 30:
            raise ValueError(f'incomplete pagination {len(seen)}/{expected}')
        page += 1
    return {'uploads': len(posted), 'seconds': sum(posted.values()),
            'shorts': sum(t < 1200 for t in posted.values())}


async def main(shard, shards):
    from bilibili_api import user
    board = json.loads(Path('_site/data/creators.json').read_text())
    out = Path(f'durations-{shard}.json')
    results = {}
    def save():
        out.write_text(json.dumps(dict(start=board['start'], end=board['end'], results=results)))
    save()
    pending = board['rows'][shard::shards]
    for attempt in range(2):
        failed = []
        for row in pending:
            mid = row['mid']
            try:
                stat = await scan(user.User(int(mid)), board['start'], board['end'])
                if stat['uploads'] < row['count']:
                    raise ValueError(f"only {stat['uploads']} of at least {row['count']}")
                results[mid] = stat
                save()
                print(mid, row['author'], stat, flush=True)
            except Exception as exc:
                print(mid, row['author'], str(exc)[:120], flush=True)
                failed.append(row)
                if any(k in str(exc) for k in ('-352', '412 Precondition', '429 Too Many')):
                    print('暂停此分组，保留已完成的统计')
                    return
        if not failed or attempt:
            break
        pending = failed
        await asyncio.sleep(20)


if __name__ == '__main__':
    asyncio.run(main(int(sys.argv[1]), int(sys.argv[2])))
