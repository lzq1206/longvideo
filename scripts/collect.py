import json
import pathlib
import re
import sys
import time
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[1]
PATH = ROOT / "data" / "videos.json"
HEADERS = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/131.0 Safari/537.36", "Referer": "https://www.bilibili.com/"}


EXCLUDED_CATEGORIES = {
    "音乐", "音乐综合", "乐评盘点", "音乐现场", "音乐教学", "MV",
    "原创音乐", "翻唱", "演奏", "VOCALOID·UTAU", "电音", "说唱",
    "游戏攻略", "校园学习", "课程教育", "职业职场", "教育",
}
EXCLUDED_TITLE = re.compile(
    r"四六级|考研政治|考研英语|考研数学|肖[四八].{0,12}(?:讲解|带背|分析题|精讲)"
    r"|(?:高考|中考|雅思|托福|公务员|事业编|法考|教资).{0,12}(?:备考|课程|真题|刷题|考点|词汇)"
    r"|公开课|网课|自习室|陪你学习|study\s*with\s*me|(?:全套|零基础|从零开始).{0,12}(?:课程|教学|教程)"
    r"|歌单|纯音乐|背景音乐|助眠音乐|音乐合辑|音乐制作人.{0,20}回顾|歌剧老师.{0,12}锐评"
    r"|(?:演唱会|音乐节|音乐会).{0,12}(?:全场|完整版|实录)|(?:首首动听|无损音乐)"
    r"|游戏攻略|通关攻略|通关流程|全结局全剧情流程|(?:通关|收集|玩法|关卡|养成|配队|新手|开荒|保姆级).{0,8}(?:攻略|指南|教学)|(?:攻略|指南).{0,8}(?:配队|开荒|通关|养成)|全(?:流程|收集|成就|结局).{0,10}(?:攻略|教程)|阵容搭配|技能加点",
    re.IGNORECASE,
)


def excluded(video):
    return (video.get("category", video.get("tname", "")) in EXCLUDED_CATEGORIES
            or bool(EXCLUDED_TITLE.search(video.get("title") or "")))


def fetch(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=HEADERS), timeout=25) as response:
        result = json.load(response)
    if result.get("code") != 0:
        raise RuntimeError("B站接口返回: " + str(result.get("message", result.get("code"))))
    data = result["data"]
    if isinstance(data, list):
        return {"list": data}
    if not isinstance(data, dict):
        raise ValueError("榜单数据格式错误")
    return data


API = "https://api.bilibili.com/x/web-interface/"
WEEKLY_BATCH = 8


def weekly_sources(history):
    try:
        issues = fetch(API + "popular/series/list")["list"]
        numbers = sorted({row["number"] for row in issues
                          if isinstance(row.get("number"), int) and row["number"] > 0},
                         reverse=True)
    except Exception as exc:
        print(f"每周必看目录获取失败: {exc}", file=sys.stderr)
        return {}

    # Alternate recent and older years. Retry failed issues after a short cooldown.
    now = int(time.time())
    eligible = [n for n in numbers if history.get(str(n), 0) <= now]
    if len(eligible) > WEEKLY_BATCH:
        eligible = [eligible[i * (len(eligible) - 1) // (WEEKLY_BATCH - 1)]
                    for i in range(WEEKLY_BATCH)]
    return {f"popular/series/one?number={n}": str(n) for n in eligible}


def main():
    try:
        snapshot = json.loads(PATH.read_text(encoding="utf-8"))
    except FileNotFoundError:
        snapshot = {}
    previous = snapshot.get("videos", [])
    history = snapshot.get("weekly_next_check", {})
    videos = {v["bvid"]: v for v in previous if isinstance(v, dict) and v.get("bvid")}
    cached_fans = {v["mid"]: v["followers"] for v in previous if isinstance(v.get("mid"), int) and isinstance(v.get("followers"), int) and v["followers"] >= 0}
    checked, failures, accepted = {}, 0, 0
    previous_ids = set(videos)
    seen = set()
    successful = 0
    sources = [
        f"popular?ps=50&pn={page}" for page in range(1, 13)
    ] + ["ranking/v2?rid=0&type=all"]
    weekly = weekly_sources(history)
    sources.extend(["popular/precious", *weekly])
    # Rotate through older videos, with at most one seed per creator per run.
    explored = snapshot.get("related_checked", {})
    related = {}
    authors = set()
    cutoff = time.time() - 30 * 86400
    for video in sorted(previous, key=lambda v: (explored.get(v["bvid"], 0), v["published"])):
        if video["published"] > cutoff or video["mid"] in authors or excluded(video):
            continue
        bvid = video["bvid"]
        if not re.fullmatch(r"BV[0-9A-Za-z]{10}", bvid):
            continue
        related[f"archive/related?bvid={bvid}"] = bvid
        authors.add(video["mid"])
        if len(related) == 6:
            break
    sources.extend(related)
    weekly_unavailable = False
    popular_exhausted = False
    for source in sources:
        if source.startswith("popular?") and popular_exhausted:
            continue
        issue = weekly.get(source)
        if issue and weekly_unavailable:
            continue
        if source in related:
            explored[related[source]] = int(time.time())
        if issue:
            history[issue] = int(time.time()) + 86400
        incomplete = False
        try:
            data = fetch(API + source)
            if issue and not data.get("list"):
                raise RuntimeError("该期暂无数据")
            if not isinstance(data.get("list"), list):
                raise RuntimeError("热门数据格式错误")
        except Exception as exc:
            if issue and "-352" in str(exc):
                weekly_unavailable = True
            print(f"采集 {source} 失败: {exc}", file=sys.stderr)
            if source.startswith("popular?"):
                popular_exhausted = True
            time.sleep(1)
            continue
        successful += 1
        if source.startswith("popular?"):
            popular_exhausted = bool(data.get("no_more")) or not data["list"]
        for item in data["list"]:
            duration, views = item.get("duration"), item.get("stat", {}).get("view")
            mid, bvid = item.get("owner", {}).get("mid"), item.get("bvid", "")
            if not isinstance(duration, int) or not isinstance(views, int) or duration < 1200 or views < 500000 or not isinstance(mid, int) or mid <= 0 or not re.fullmatch(r"BV[0-9A-Za-z]+", bvid) or not item.get("pubdate"):
                continue
            if excluded(item):
                videos.pop(bvid, None)
                continue
            if bvid in seen:
                continue
            seen.add(bvid)
            if (issue or source in related) and mid in cached_fans and mid not in checked:
                checked[mid] = cached_fans[mid]
            if mid not in checked:
                try:
                    follower = fetch(f"https://api.bilibili.com/x/relation/stat?vmid={mid}").get("follower")
                    if not isinstance(follower, int) or follower < 0:
                        raise ValueError("粉丝数不可用")
                    checked[mid] = follower
                except Exception as exc:
                    print(f"UP主 {mid} 粉丝数请求失败: {exc}", file=sys.stderr)
                    checked[mid] = cached_fans.get(mid)
                    failures += 1
                time.sleep(0.5)
            followers = checked[mid]
            if followers is None:
                if issue:
                    incomplete = True
                continue
            videos[bvid] = {"bvid": bvid, "title": item.get("title", ""), "cover": item.get("pic", ""), "author": item.get("owner", {}).get("name", ""), "mid": mid, "category": item.get("tname", ""), "followers": followers, "duration": duration, "views": views, "published": item["pubdate"]}
            accepted += 1
        if issue and not incomplete:
            history[issue] = int(time.time()) + 90 * 86400
        time.sleep(1)
    if not successful:
        raise SystemExit("未获取到任何榜单，保留已有目录")
    values = [v for v in videos.values() if not excluded(v) and v.get("published", 0) > 0 and v.get("duration", 0) >= 1200 and v.get("views", 0) >= 500000 and isinstance(v.get("followers"), int) and v["followers"] >= 0]
    values.sort(key=lambda v: v["published"], reverse=True)
    PATH.parent.mkdir(parents=True, exist_ok=True)
    PATH.write_text(json.dumps({"updated": int(time.time()), "source": "B站热门、全站排行、每周必看、入站必刷及相关推荐", "weekly_next_check": history, "related_checked": explored, "videos": values, "follower_failures": failures}, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    added = sum(v["bvid"] not in previous_ids for v in values)
    print(f"本次更新 {accepted} 条，新增 {added} 条，粉丝请求失败 {failures} 次，目录共 {len(values)} 条")

if __name__ == "__main__":
    main()
