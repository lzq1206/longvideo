"""Read public submissions in publication order, including unselected short videos."""
import asyncio
import json
import sys
from pathlib import Path

from categories import resolve_category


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


def parse_views(value):
    if isinstance(value, int) and value >= 0:
        return value
    if isinstance(value, str) and value.isdecimal():
        return int(value)
    return 0


async def scan(account, start, end, delay=1.4):
    posted = {}
    unavailable = set()
    expected = None
    page = 1
    seen = set()
    while True:
        await asyncio.sleep(delay)
        for retry in range(4):
            try:
                response = await account.get_videos(pn=page, ps=30)
                break
            except Exception as exc:
                if retry == 3 or '412' not in str(exc):
                    raise
                print('等待后重试投稿页', page, flush=True)
                await asyncio.sleep(10 * 2 ** retry)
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
                row_cat = resolve_category(row, typeid=row.get('typeid'))
                views = parse_views(row.get('play'))
                title = row.get('title') or ''
                parts = None
                try:
                    dur = seconds(row.get('length'))
                except ValueError:
                    from bilibili_api import video
                    await asyncio.sleep(delay)
                    try:
                        detail = await video.Video(bvid=bv).get_info()
                    except Exception as exc:
                        if getattr(exc, 'code', None) == -404 or '错误代码：-404' in str(exc):
                            print('无时长且详情不可用', bv, row.get('title'), flush=True)
                            unavailable.add(bv)
                            continue
                        raise
                    if detail.get('bvid') != bv or not detail.get('duration', 0) > 0:
                        raise ValueError(f'unknown duration {bv}')
                    dur = int(detail['duration'])
                    views = parse_views((detail.get('stat') or {}).get('view')) or views
                    title = detail.get('title') or title
                    row_cat = resolve_category(detail, fallback=row_cat, typeid=row.get('typeid'))
                    raw_parts = detail.get('videos')
                    if isinstance(raw_parts, int) and raw_parts > 0:
                        parts = raw_parts
                entry = {'bvid': bv, 'title': title, 'duration': dur, 'views': views, 'category': row_cat}
                if parts:
                    entry['parts'] = parts
                posted[bv] = entry
        # Space uploads are ordered newest first. Ignore an isolated old pin.
        past_window = len(dates) >= 2 and max(dates[-2:]) < start
        if past_window or len(seen) == expected:
            break
        if len(seen) == before or page * 30 >= expected or len(rows) < 30:
            raise ValueError(f'incomplete pagination {len(seen)}/{expected}')
        page += 1
    videos = list(posted.values())
    return {
        'unavailable': len(unavailable - posted.keys()),
        'uploads': len(videos),
        'seconds': sum(v['duration'] for v in videos),
        'shorts': sum(v['duration'] < 1200 for v in videos),
        'videos': videos,
    }


async def main(shard, shards):
    from bilibili_api import user
    board = json.loads(Path('_site/data/creators.json').read_text())
    out = Path(f'durations-{shard}.json')
    results = {}
    def save():
        out.write_text(json.dumps(dict(start=board['start'], end=board['end'], results=results), ensure_ascii=False))
    save()
    previous = json.loads(Path('data/creators.json').read_text())
    same_formula = previous.get('end') == board['end'] and previous.get('formulaVersion') == board.get('formulaVersion')
    done = {r['mid'] for r in previous['rows'] if r.get('uploads') and r.get('allMean') is not None} if same_formula else set()
    pending = [r for r in board['rows'] if r['mid'] not in done][shard::shards]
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
                summary = {k: v for k, v in stat.items() if k != 'videos'}
                print(mid, row['author'], summary, flush=True)
            except Exception as exc:
                print(mid, row['author'], str(exc).splitlines()[0][:100], flush=True)
                failed.append(row)
                if any(k in str(exc) for k in ('-352', '412 Precondition', '429 Too Many')):
                    print('暂停此分组，保留已完成的统计')
                    return
        if not failed or attempt:
            break
        pending = failed
        await asyncio.sleep(60)


if __name__ == '__main__':
    asyncio.run(main(int(sys.argv[1]), int(sys.argv[2])))
