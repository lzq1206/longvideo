import json, time, urllib.request, pathlib, sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
HEADERS = {'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/131.0 Safari/537.36', 'Referer': 'https://www.bilibili.com/'}

def fetch(url):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=25) as response:
        result = json.load(response)
    if result.get('code') != 0:
        raise RuntimeError('B站接口返回: ' + str(result.get('message', result.get('code'))))
    return result['data']

def main():
    path = ROOT / 'data/videos.json'
    try:
        previous = json.loads(path.read_text(encoding='utf-8'))['videos']
    except (FileNotFoundError, KeyError, ValueError):
        previous = []
    videos = {v['bvid']: v for v in previous}
    collected = 0
    for page in range(1, 11):
        try:
            data = fetch(f'https://api.bilibili.com/x/web-interface/popular?ps=50&pn={page}')
            for item in data.get('list', []):
                duration, views = item.get('duration', 0), item.get('stat', {}).get('view', 0)
                if duration < 1200 or views < 500000 or not item.get('bvid') or not item.get('pubdate'):
                    continue
                videos[item['bvid']] = {'bvid': item['bvid'], 'title': item.get('title', ''), 'cover': item.get('pic', ''), 'author': item.get('owner', {}).get('name', ''), 'duration': duration, 'views': views, 'published': item['pubdate']}
                collected += 1
            time.sleep(1)
        except Exception as exc:
            print(f'采集第 {page} 页失败: {exc}', file=sys.stderr)
            if page == 1:
                raise
            break
    # Keep a bounded rolling catalogue. Old entries retain their last observed view count.
    cutoff = time.time() - 365 * 86400
    values = [v for v in videos.values() if v.get('published', 0) >= cutoff and v.get('duration', 0) >= 1200 and v.get('views', 0) >= 500000]
    values.sort(key=lambda v: v['published'], reverse=True)
    output = {'updated': int(time.time()), 'source': 'B站热门', 'videos': values[:3000]}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(output, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8')
    print(f'采集到 {collected} 条符合条件的视频，目录共 {len(output["videos"])} 条')

if __name__ == '__main__':
    main()
