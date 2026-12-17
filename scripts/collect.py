import json
import pathlib
import re
import sys
import time
import urllib.request
from categories import category_index, resolve_category

ROOT = pathlib.Path(__file__).resolve().parents[1]
PATH = ROOT / "data" / "videos.json"
HEADERS = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/131.0 Safari/537.36", "Referer": "https://www.bilibili.com/"}


EXCLUDED_CATEGORIES = {
    "音乐", "AI音乐", "音乐粉丝饭拍", "电台", "音乐综合", "乐评盘点", "音乐现场", "音乐教学", "MV",
    "原创音乐", "翻唱", "演奏", "VOCALOID·UTAU", "电音", "说唱",
    "游戏攻略", "校园学习", "课程教育", "职业职场", "教育", "直播回放",
}
EXCLUDED_TITLE = re.compile(
    r"四六级|考研政治|考研英语|考研数学|肖[四八].{0,12}(?:讲解|带背|分析题|精讲)"
    r"|(?:高考|中考|雅思|托福|公务员|事业编|法考|教资).{0,12}(?:备考|课程|真题|刷题|考点|词汇)"
    r"|公开课|网课|自习室|陪你学习|study\s*with\s*me|(?:全套|零基础|从零开始).{0,12}(?:课程|教学|教程)"
    r"|歌单|纯音乐|背景音乐|助眠音乐|音乐合辑|音乐制作人.{0,20}回顾|歌剧老师.{0,12}锐评"
    r"|(?:演唱会|音乐节|音乐会).{0,12}(?:全场|完整版|实录)|(?:首首动听|无损音乐)"
    r"|直播回放|直播录像|首播回放|全场回放"
    r"|(?:4K|蓝光|高清|原盘).{0,10}(?:独家)?修复.{0,20}(?:国语|粤语|中字|完整版|未删减)"
    r"|游戏攻略|通关攻略|通关流程|全结局全剧情流程|(?:通关|收集|玩法|关卡|养成|配队|新手|开荒|保姆级).{0,8}(?:攻略|指南|教学)|(?:攻略|指南).{0,8}(?:配队|开荒|通关|养成)|全(?:流程|收集|成就|结局).{0,10}(?:攻略|教程)|阵容搭配|技能加点",
    re.IGNORECASE,
)


GAME_CATEGORY = re.compile(r"游戏|电竞|电子竞技|手游|网游|单机|主机|桌游|音游|GMV|MUGEN", re.I)
GAME_PREVIEW = re.compile(
    r"前瞻|预告|先导片|实机(?:演示|展示|玩法|首曝)|抢先(?:看|试玩|体验)|首曝|首测|试玩"
    r"|游戏内容介绍|新游速递|新作发布|发布会|直面会|体验服|测试服|爆料|初窥|版本发布|开发者直播"
    r"|showcase|trailer|preview", re.I
)
CROSS_CATEGORY_PREVIEW = re.compile(
    r"(?:游戏|新游|手游|网游|版本|DLC).{0,16}(?:前瞻|预告|实机演示|发布会|爆料)"
    r"|前瞻特别节目|游戏直面会|实机玩法初窥|实机演示|新游试玩", re.I
)


# Licensed full programmes use dedicated zones. Animation/film commentary,
# original shorts and creator-made variety shows share normal upload zones.
PROGRAM_ZONES = {
    "国产电影", "华语电影", "欧美电影", "日本电影", "其他国家", "其他电影", "电影",
    "国产剧", "海外剧", "电视剧", "连载动画", "完结动画", "国产动画", "番剧",
    "布袋戏", "动态漫·广播剧", "官方延伸",
}
PROGRAM_TIDS = {13, 23, 32, 33, 83, 145, 146, 147, 152, 153, 169, 185, 187, 195}
PROGRAM_ACCOUNTS = {15773384, 98627270, 7584632}
PROGRAM_NAME = re.compile(r"(?:哔哩哔哩|bilibili)(?:电影|番剧|国创|电视剧|纪录片|综艺|影视)(?:官方)?", re.I)
PROGRAM_URL = re.compile(r"^(?:(?:https?:)?//(?:www\.|m\.)?bilibili\.com)?/bangumi/play/(?:ep|ss)\d+", re.I)
REPOST_TITLE = re.compile(
    r"^(?:中国)?经典动画[（(](?:合集|全集)[）)]"
    r"|^【(?:央视|CCTV|BBC|NHK|国家地理)纪录片】.*(?:全\s*\d+\s*集|第\s*\d+\s*集|全集)"
    r"|^【(?:搬运|转载)】.{0,35}(?:动画片|动画全集|电影正片|电视剧|纪录片)"
    r"|(?:动画片|美术片|电视剧|电影正片|纪录片).{0,15}(?:集锦搬运|全集搬运|整季搬运)$", re.I
)


def is_program(video):
    owner = video.get("owner") or {}
    mid = owner.get("mid") or video.get("mid")
    name = owner.get("name") or video.get("author") or ""
    if str(mid).isdigit() and int(mid) in PROGRAM_ACCOUNTS:
        return True
    if PROGRAM_NAME.fullmatch(name.strip()) or resolve_category(video) in PROGRAM_ZONES:
        return True
    for key in ("tid", "typeid"):
        tid = video.get(key)
        if str(tid).isdigit() and int(tid) in PROGRAM_TIDS:
            return True
    if any(PROGRAM_URL.match(video.get(k) or "") for k in ("redirect_url", "url", "uri")):
        return True
    return bool(REPOST_TITLE.search((video.get("title") or "").strip()))


# Titles indicating compiled episodes, multi-work recaps, or one-sitting collections.
COMPILATION_TITLE = re.compile(
    r"合集|合辑|合刊|合订本|总集篇|大合集|精编版|整合版|全集|抢先版|抢先看|"
    r"超长电影版|超长合集|超长纯享|爽看版|拜年纪|拜年祭|新春会|贺年纪|一口气喊|"
    r"一口气.{0,28}(?:看|追|读|刷|听|讲|说|盘|补|聊|撸|背完|回顾|速通|纯享|完整|连播|小时|分钟|细嗦)|"
    r"(?:[0-9一二三四五六七八九十百]+)\s*(?:分钟|小时|h).{0,6}(?:看完|讲完|刷完|补完|读完)|"
    r"(?:一|1)次(?:性)?(?:看|刷|读|听|追)(?:完|爽|过瘾|个够|懂)|"
    r"(?:一集|一期|一条视频)(?:看|讲|聊|补|追|刷)完|"
    r"无缝(?:衔接|连接)|"
    r"(?:映前|观前|看前|开播前).{0,10}(?:必看|必补|补课|补完|只需补|前史)|"
    r"(?:终极|极速|快速|零门槛|0门槛).{0,10}(?:补课|补完|速通|看懂)|"
    r"(?:速通|讲透|回顾|补完|补课|串讲|重温|细嗦|解说|盘点).{0,24}(?<!第)(?:[2-9]|[1-9]\d+|[两二三四五六七八九十百]+)\s*(?:部(?:电影|影视剧|剧集|作品|番|大片|动画)|季(?:剧|动画|番)?)|"
    r"(?:[0-9一二三四五六七八九十百两]+)集全|全(?:[0-9一二三四五六七八九十百两]+)[季集]|"
    r"(?:整季|全季|全系列).{0,8}(?:连播|看完|解说|完整版|打包|补完|速通)|"
    r"打包(?:看|解说|合集)|(?:全剧|全季|全部剧情).{0,8}(?:看完|解说|连播)|"
    r"(?:[0-9一二三四五六七八九十百两]+)季(?:全|连(?:讲|看|播|刷))|"
    r"(?:第)?[0-9零〇一二三四五六七八九十百两]+[季部]?[-—–~至到]+[0-9零〇一二三四五六七八九十百两]+[季部]",
    re.I,
)

# Multi-P videos whose P1 is shorter than 20 minutes or whose trailing parts are filler/bait.
PADDED_PART_TITLE = re.compile(
    r"后续|评论区|置顶|占时长|凑时长|水时长|防吞|防和谐|往期回顾|精彩回顾",
    re.I,
)


def is_padded_pages(pages):
    if not isinstance(pages, list) or len(pages) <= 1:
        return False
    p1_dur = pages[0].get("duration") if isinstance(pages[0], dict) else None
    if isinstance(p1_dur, int) and p1_dur < 1200:
        return True
    for pg in pages[1:]:
        if isinstance(pg, dict) and PADDED_PART_TITLE.search(pg.get("part") or ""):
            return True
    return False


def excluded(video):
    if video.get("padded_part"):
        return True
    p1_dur = video.get("p1_duration")
    if isinstance(p1_dur, int) and p1_dur < 1200:
        return True
    if is_padded_pages(video.get("pages")):
        return True
    category = resolve_category(video)
    title = video.get("title") or ""
    return bool(is_program(video) or COMPILATION_TITLE.search(title) or category in EXCLUDED_CATEGORIES or EXCLUDED_TITLE.search(title)
                or CROSS_CATEGORY_PREVIEW.search(title)
                or (GAME_CATEGORY.search(category) and GAME_PREVIEW.search(title)))


def fetch(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=HEADERS), timeout=25) as response:
        result = json.load(response)
    if result.get("code") != 0:
        raise RuntimeError(f"B站接口返回 {result.get('code')}: {result.get('message', '')}")
    data = result["data"]
    if isinstance(data, list):
        return {"list": data}
    if not isinstance(data, dict):
        raise ValueError("榜单数据格式错误")
    return data


API = "https://api.bilibili.com/x/web-interface/"
WEEKLY_BATCH = 8


# Sample broad Bilibili leaderboards. Each group is visited before repeating.
REGIONS = {
    36: ("科学科普", "人文历史", "财经商业", "社科·法律·心理", "设计·创意"),
    188: ("数码", "软件应用", "极客DIY", "科工机械", "计算机技术"),
    181: ("影视杂谈", "影视剪辑", "影视综合", "小剧场", "短片"),
    160: ("日常", "出行", "搞笑", "家居房产"),
    211: ("美食记录", "美食探店", "美食侦探", "美食制作"),
    217: ("动物二创", "野生动物", "喵星人", "动物综合"),
    223: ("赛车", "购车攻略", "汽车生活", "汽车知识科普"),
    234: ("篮球", "足球", "竞技体育", "运动综合"),
    1: ("动漫杂谈", "动画综合", "同人·手书"),
    5: ("娱乐杂谈", "综艺", "明星综合"),
}


def section_sources(previous, last_checked):
    counts = {}
    for video in previous:
        category = video.get("category")
        counts[category] = counts.get(category, 0) + 1

    def priority(rid):
        total = sum(counts.get(name, 0) for name in REGIONS[rid])
        return last_checked.get(str(rid), 0), total, rid

    selected = sorted(REGIONS, key=priority)[:5]
    return {f"ranking/v2?rid={rid}&type=all": str(rid) for rid in selected}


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


# Each row is a sample from one award year. A creator can have won in other years.
# https://www.bilibili.com/read/cv30518382/
# https://www.bilibili.com/read/cv40289035/
# https://www.bilibili.com/opus/1158888601503662083
POWER_UP = {
    2018: (927587, 122879),          # 木鱼水心、敖厂长
    2019: (946974, 1577804),         # 影视飓风、某幻君
    2020: (39627524, 546195),        # 食贫道、老番茄
    2021: (517327498, 163637592),    # 罗翔说刑法、老师好我叫何同学
    2022: (168598, 63231),        # 逍遥散人、泛式
    2023: (520819684, 323024456),    # 小Lin说、雨琪在芬兰
    2024: (25876945, 17819768),      # 极客湾、电影最TOP
    2025: (23947287, 10119428),      # 小约翰可汗、小片片说大片
}


CURATED_CREATORS = (
    286737038,  # 十七岁歌手想打中单
)

WATCHLIST_MIN_VIEWS = 100000
WATCHLIST_WINDOW = 30 * 86400
WATCHLIST_MAX = 400
WATCHLIST_BATCH = 35


def season_videos(mid, max_seasons=4):
    """Fetch long-form candidates from a creator's public space seasons (no WBI required)."""
    try:
        data = fetch(f"https://api.bilibili.com/x/polymer/web-space/seasons_series_list?mid={mid}&page_num=1&page_size=20")
    except Exception as exc:
        print(f"UP主 {mid} 合集列表获取失败: {exc}", file=sys.stderr)
        return []
    seasons = (data.get("items_lists") or {}).get("seasons_list") or []
    archives = {}
    for season in seasons[:max_seasons]:
        meta = season.get("meta") or {}
        sid = meta.get("season_id")
        rows = list(season.get("archives") or [])
        if sid and (meta.get("total") or 0) > len(rows):
            time.sleep(0.5)
            try:
                full = fetch(f"https://api.bilibili.com/x/polymer/web-space/seasons_archives_list?mid={mid}&season_id={sid}&page_num=1&page_size=30")
                rows = list(full.get("archives") or rows)
            except Exception as exc:
                print(f"UP主 {mid} 合集 {sid} 获取失败: {exc}", file=sys.stderr)
        for row in rows:
            bvid = row.get("bvid")
            if bvid and bvid not in archives:
                archives[bvid] = row
    works = []
    cutoff = time.time() - WATCHLIST_WINDOW
    for row in archives.values():
        dur = row.get("duration") or 0
        views = (row.get("stat") or {}).get("view") or 0
        if not isinstance(dur, int) or dur < 1200 or not isinstance(views, int) or views < WATCHLIST_MIN_VIEWS:
            continue
        if excluded(row):
            continue
        if views >= 500000:
            time.sleep(0.5)
            try:
                detail = fetch(API + "view?bvid=" + row["bvid"])
                if detail.get("owner", {}).get("mid") == mid and not excluded(detail):
                    works.append(detail)
            except Exception as exc:
                print(f"合集视频详情失败 {row['bvid']}: {exc}", file=sys.stderr)
                if any(code in str(exc) for code in ("412", "429", "-352")):
                    break
        elif (row.get("pubdate") or 0) >= cutoff:
            works.append({**row, "owner": {"mid": mid, "name": ""}})
    return works


def creator_videos(mid, round_number, fallback=()):
    if mid in PROGRAM_ACCOUNTS:
        return []
    works = fetch(f"https://api.bilibili.com/x/space/masterpiece?vmid={mid}")["list"]
    works = [item for item in works if item.get("owner", {}).get("mid") == mid and not excluded(item)]
    if not works:
        try:
            pinned = fetch(f"https://api.bilibili.com/x/space/top/arc?vmid={mid}")
            if pinned.get("owner", {}).get("mid") == mid and not excluded(pinned):
                works = [pinned]
        except RuntimeError as exc:
            if "53016" not in str(exc):
                raise
    if not works:
        works = season_videos(mid)
    if not works:
        # With no pin or public seasons, seed recommendations from a previously verified upload.
        if not fallback:
            return []
        seed = fallback[round_number % len(fallback)]
        rows = fetch(API + "archive/related?bvid=" + seed)["list"]
        return [row for row in rows if row.get("owner", {}).get("mid") == mid and not excluded(row)]
    seeds = [v for v in works if (v.get("duration") or 0) >= 1200 and not excluded(v)] or works
    seed = seeds[round_number % len(seeds)].get("bvid", "")
    if re.fullmatch(r"BV[0-9A-Za-z]{10}", seed):
        time.sleep(1)
        try:
            related = fetch(API + "archive/related?bvid=" + seed)["list"]
            works.extend(item for item in related if item.get("owner", {}).get("mid") == mid and not excluded(item))
        except Exception as exc:
            print(f"百大 UP {mid} 相关推荐失败: {exc}", file=sys.stderr)
    return works


def prune_watchlist(watchlist, videos, now=None):
    now = now or int(time.time())
    cutoff = now - WATCHLIST_WINDOW
    kept = {
        bvid: entry for bvid, entry in watchlist.items()
        if bvid not in videos
        and isinstance(entry, dict)
        and isinstance(entry.get("published"), int)
        and entry["published"] >= cutoff
        and re.fullmatch(r"BV[0-9A-Za-z]+", bvid)
    }
    if len(kept) > WATCHLIST_MAX:
        top = sorted(kept.items(), key=lambda kv: kv[1]["published"], reverse=True)[:WATCHLIST_MAX]
        kept = dict(top)
    return kept


def check_watchlist(watchlist, videos, known, cached_fans, checked):
    """Recheck slow-burn recent long videos and promote any that crossed 500k views."""
    now = int(time.time())
    watchlist = prune_watchlist(watchlist, videos, now)
    order = sorted(watchlist.items(), key=lambda kv: (kv[1].get("checked", 0), -kv[1]["published"]))
    promoted = 0
    for bvid, entry in order[:WATCHLIST_BATCH]:
        entry["checked"] = now
        try:
            info = fetch(API + "view?bvid=" + bvid)
        except Exception as exc:
            msg = str(exc)
            if any(code in msg for code in ("-404", "62002")):
                watchlist.pop(bvid, None)
                continue
            print(f"观察池复查失败 {bvid}: {exc}", file=sys.stderr)
            if any(code in msg for code in ("412", "429", "-352")):
                break
            time.sleep(0.6)
            continue
        duration = info.get("duration")
        views = (info.get("stat") or {}).get("view")
        owner = info.get("owner") or {}
        mid = owner.get("mid")
        pubdate = info.get("pubdate") or entry["published"]
        cat = resolve_category(info, fallback=known.get(bvid, ""))
        if (not isinstance(duration, int) or duration < 1200 or not isinstance(views, int)
                or not isinstance(mid, int) or mid <= 0 or is_program(info)
                or excluded({**info, "category": cat})):
            watchlist.pop(bvid, None)
            time.sleep(0.5)
            continue
        if views < 500000:
            time.sleep(0.5)
            continue
        if mid not in checked:
            if mid in cached_fans:
                checked[mid] = cached_fans[mid]
            else:
                try:
                    follower = fetch(f"https://api.bilibili.com/x/relation/stat?vmid={mid}").get("follower")
                    if isinstance(follower, int) and follower >= 0:
                        checked[mid] = follower
                except Exception as exc:
                    print(f"UP主 {mid} 粉丝数请求失败: {exc}", file=sys.stderr)
                time.sleep(0.4)
        followers = checked.get(mid)
        if followers is None:
            time.sleep(0.5)
            continue
        pages = info.get("pages") or []
        parts = len(pages) if pages else (info.get("videos") if isinstance(info.get("videos"), int) and info.get("videos") > 0 else 1)
        record = {
            "parts": parts, "bvid": bvid, "title": info.get("title", ""),
            "cover": info.get("pic", ""), "author": owner.get("name", ""),
            "mid": mid, "category": cat, "followers": followers,
            "duration": duration, "views": views, "published": pubdate,
        }
        if len(pages) > 1 and isinstance(pages[0].get("duration"), int):
            record["p1_duration"] = pages[0]["duration"]
        staff = info.get("staff")
        record["staff"] = len(staff) if isinstance(staff, list) and len(staff) > 1 else 1
        videos[bvid] = record
        watchlist.pop(bvid, None)
        promoted += 1
        time.sleep(0.5)
    print(f"慢热观察池复查转正 {promoted} 条，池内剩余 {len(watchlist)} 条")
    return watchlist


VARIETY_CATEGORIES = {"综艺", "搞笑", "日常", "娱乐杂谈", "娱乐粉丝创作", "明星综合", "美食测评"}
VARIETY_TITLE = re.compile(
    r"羊村|小羊村|羊庄|马家屯|下一个是谁|出发吧少年|谋\s*权\s*篡\s*位|小潮team|"
    r"团综|综艺|真人秀|捉迷藏|躲猫猫|狼人杀|密室逃脱|大逃脱|谁是卧底|全员|"
    r"挑战赛|运动会|嘉年华|团建|联欢会|城市大富翁|无间广场|贱谍过家家|躲狗狗|回村的诱惑|惊天动地",
    re.I,
)
NUMBERED_VARIETY = re.compile(
    r"[（(]\s*[0-9一二三四五六七八九十①②③④⑤⑥⑦⑧⑨⑩]+\s*[)）]|"
    r"第[一二三四五六七八九十\d]+季\s*[（(【\[]?\s*\d{1,2}|"
    r"[》】\]]\s*0?\d{1,2}(?:\s|$|[：:！!？?])|【[^】]{1,12}\s+0?\d{1,2}】"
)


def needs_staff_check(video):
    if "staff" in video:
        return False
    if video.get("is_cooperation"):
        return True
    cat = video.get("category") or ""
    title = video.get("title") or ""
    return cat in VARIETY_CATEGORIES or bool(VARIETY_TITLE.search(title)) or bool(NUMBERED_VARIETY.search(title))


def backfill_staff(values):
    missing = [v for v in values if needs_staff_check(v)]
    missing.sort(key=lambda v: (v.get("staff_checked", 0), -v.get("views", 0)))
    for video in missing[:120]:
        video["staff_checked"] = int(time.time())
        try:
            info = fetch("https://api.bilibili.com/x/web-interface/view?bvid=" + video["bvid"])
            staff = info.get("staff")
            video["staff"] = len(staff) if isinstance(staff, list) and len(staff) > 1 else 1
            pages = info.get("pages")
            if isinstance(pages, list) and pages:
                video["parts"] = len(pages)
                if len(pages) > 1:
                    p1_dur = pages[0].get("duration")
                    if isinstance(p1_dur, int):
                        video["p1_duration"] = p1_dur
                    if is_padded_pages(pages):
                        video["padded_part"] = True
            video.pop("staff_checked", None)
            video.pop("is_cooperation", None)
        except Exception as exc:
            print(f"联合投稿人数查询失败 {video['bvid']}: {exc}", file=sys.stderr)
            if any(code in str(exc) for code in ("412", "429", "-352")):
                break
        time.sleep(0.6)
    print("待补参演人数数量", sum(needs_staff_check(v) for v in values))


def backfill_parts(values):
    missing = [v for v in values if not v.get("parts") or (v.get("parts", 1) > 1 and "p1_duration" not in v)]
    missing.sort(key=lambda v: (v.get("parts_checked", 0), -v["duration"]))
    for video in missing[:300]:
        video["parts_checked"] = int(time.time())
        try:
            pages = fetch("https://api.bilibili.com/x/player/pagelist?bvid=" + video["bvid"])["list"]
            if pages:
                video["parts"] = len(pages)
                if len(pages) > 1:
                    p1_dur = pages[0].get("duration")
                    if isinstance(p1_dur, int):
                        video["p1_duration"] = p1_dur
                    if is_padded_pages(pages):
                        video["padded_part"] = True
                del video["parts_checked"]
        except Exception as exc:
            print(f"分P查询失败 {video['bvid']}: {exc}", file=sys.stderr)
            if any(code in str(exc) for code in ("412", "429", "-352")):
                break
        time.sleep(0.6)
    print("待补分P数量", sum(not v.get("parts") for v in values))


def merge_metadata(item, previous, categories):
    """Keep category evidence even when a second feed repeats a BV."""
    bvid = item["bvid"]
    cat = resolve_category(item, fallback=categories.get(bvid, ""))
    if cat:
        categories[bvid] = cat
        if previous is not None:
            previous["category"] = cat
    if previous is not None and not previous.get("parts"):
        parts = item.get("videos")
        if type(parts) is int and parts > 0:
            previous["parts"] = parts
    return cat


def main():
    try:
        snapshot = json.loads(PATH.read_text(encoding="utf-8"))
    except FileNotFoundError:
        snapshot = {}
    previous = snapshot.get("videos", [])
    archives = [json.loads(p.read_text(encoding="utf-8"))
                for p in [*sorted(PATH.parent.glob("history-*.json")), PATH.with_name("archive.json")]
                if p.exists()]
    known = category_index([*archives, snapshot])
    for v in previous:
        if v.get("bvid") in known:
            v["category"] = known[v["bvid"]]
    history = snapshot.get("weekly_next_check", {})
    watchlist = dict(snapshot.get("watchlist") or {})
    videos = {v["bvid"]: v for v in previous if isinstance(v, dict) and v.get("bvid")}
    cached_fans = {v["mid"]: v["followers"] for v in previous if isinstance(v.get("mid"), int) and isinstance(v.get("followers"), int) and v["followers"] >= 0}
    for group in archives:
        for v in group["videos"]:
            if isinstance(v.get("followers"), int) and v["followers"] >= 0:
                cached_fans.setdefault(v["mid"], v["followers"])
    checked, failures, accepted = {}, 0, 0
    previous_ids = set(videos)
    seen = set()
    successful = 0
    sources = [
        f"popular?ps=50&pn={page}" for page in range(1, 13)
    ] + ["ranking/v2?rid=0&type=all"]
    section_history = snapshot.get("section_checked", {})
    sections = section_sources(previous, section_history)
    sources.extend(sections)
    section_time = int(time.time())
    weekly = weekly_sources(history)
    sources.extend(["popular/precious", *weekly])
    # Rotate through both older and recent videos for related recommendations (1 seed per creator).
    explored = snapshot.get("related_checked", {})
    related = {}
    authors = set()
    cutoff = time.time() - WATCHLIST_WINDOW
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
    recent_seeds = 0
    for video in sorted(previous, key=lambda v: (explored.get(v["bvid"], 0), -v.get("views", 0))):
        if video["published"] <= cutoff or video["mid"] in authors or excluded(video):
            continue
        bvid = video["bvid"]
        if not re.fullmatch(r"BV[0-9A-Za-z]{10}", bvid):
            continue
        related[f"archive/related?bvid={bvid}"] = bvid
        authors.add(video["mid"])
        recent_seeds += 1
        if recent_seeds == 6:
            break
    sources.extend(related)
    rotation = snapshot.get("power_up_rotation", 0)
    # Add each historical account to regular rotation after its full scan.
    completed = set()
    for group in archives:
        progress = group.get("progress", {})
        completed.update(int(uid) for uid, state in progress.items() if state["complete"])
    pools = {year: list(pair) for year, pair in POWER_UP.items()}
    roster = json.loads((ROOT / "scripts/power_up.json").read_text(encoding="utf-8"))
    for author in roster:
        if author["mid"] in completed:
            for year in author["years"]:
                if author["mid"] not in pools[year]:
                    pools[year].append(author["mid"])
    creators = {}
    for year, mids in pools.items():
        for offset in range(len(mids)):
            mid = mids[(rotation + offset) % len(mids)]
            if mid not in creators.values():
                creators[f"power-up/{year}"] = mid
                break
    # Also rotate active non-Power-UP long-video creators and curated creators.
    power_mids = {m for mids in pools.values() for m in mids}
    active_counts = {}
    for v in previous:
        m = v.get("mid")
        if isinstance(m, int) and m > 0 and m not in power_mids and m not in PROGRAM_ACCOUNTS and not excluded(v):
            active_counts[m] = active_counts.get(m, 0) + 1
    active_pool = list(CURATED_CREATORS) + [
        m for m, cnt in sorted(active_counts.items(), key=lambda kv: (-kv[1], kv[0]))
        if cnt >= 2 and m not in CURATED_CREATORS
    ]
    if active_pool:
        for slot in range(min(3, len(active_pool))):
            mid = active_pool[(rotation * 3 + slot) % len(active_pool)]
            if mid not in creators.values():
                creators[f"active-creator/{slot}"] = mid
    seeds_by_mid = {mid: {} for mid in creators.values()}
    for group in [snapshot, *archives]:
        for v in group.get("videos", []):
            if (v["mid"] in seeds_by_mid and re.fullmatch(r"BV[0-9A-Za-z]{10}", v["bvid"])
                    and not excluded(v)):
                seeds_by_mid[v["mid"]][v["bvid"]] = None
    sources.extend(creators)
    creator_added = 0
    weekly_unavailable = False
    popular_exhausted = False
    for source in sources:
        if source.startswith("popular?") and popular_exhausted:
            continue
        if source in sections:
            section_history[sections[source]] = section_time
        previous_size = len(videos)
        issue = weekly.get(source)
        if issue and weekly_unavailable:
            continue
        if source in related:
            explored[related[source]] = int(time.time())
        if issue:
            history[issue] = int(time.time()) + 86400
        incomplete = False
        try:
            if source in creators:
                mid = creators[source]
                works = creator_videos(mid, rotation // 2, list(seeds_by_mid[mid]))
                data = {"list": works}
            else:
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
            pubdate = item.get("pubdate")
            if not isinstance(duration, int) or not isinstance(views, int) or duration < 1200 or not isinstance(mid, int) or mid <= 0 or not re.fullmatch(r"BV[0-9A-Za-z]+", bvid) or not isinstance(pubdate, int) or pubdate <= 0:
                continue
            if views < 500000:
                if (views >= WATCHLIST_MIN_VIEWS and pubdate >= cutoff and bvid not in videos
                        and not is_program(item) and not excluded({**item, "category": resolve_category(item, fallback=known.get(bvid, ""))})):
                    watchlist.setdefault(bvid, {"published": pubdate, "checked": 0})
                continue
            # Filter the raw response before requesting any additional metadata.
            if is_program(item):
                seen.add(bvid)
                videos.pop(bvid, None)
                continue
            category = merge_metadata(item, videos.get(bvid), known)
            if excluded({**item, "category": category}):
                seen.add(bvid)
                videos.pop(bvid, None)
                continue
            if bvid in seen:
                continue
            seen.add(bvid)
            if (issue or source in related or source in creators) and mid in cached_fans and mid not in checked:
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
            if source in creators and bvid not in previous_ids:
                creator_added += 1
            parts = item.get("videos")
            prev_entry = videos.get(bvid, {})
            if type(parts) is not int or parts < 1:
                parts = prev_entry.get("parts")
            record = {"parts": parts, "bvid": bvid, "title": item.get("title", ""), "cover": item.get("pic", ""), "author": item.get("owner", {}).get("name", ""), "mid": mid, "category": category, "followers": followers, "duration": duration, "views": views, "published": pubdate}
            if parts and parts > 1 and isinstance(prev_entry.get("p1_duration"), int):
                record["p1_duration"] = prev_entry["p1_duration"]
            raw_staff = item.get("staff")
            if isinstance(raw_staff, list) and len(raw_staff) > 1:
                record["staff"] = len(raw_staff)
            elif isinstance(prev_entry.get("staff"), int) and prev_entry["staff"] >= 1:
                record["staff"] = prev_entry["staff"]
            elif (item.get("rights") or {}).get("is_cooperation") == 1:
                record["is_cooperation"] = True
            videos[bvid] = record
            watchlist.pop(bvid, None)
            accepted += 1
        if source in sections:
            print(f"分区 {sections[source]} 候选 {len(data['list'])} 条，净增 {len(videos) - previous_size} 条")
        if issue and not incomplete:
            history[issue] = int(time.time()) + 90 * 86400
        time.sleep(1)
    if not successful:
        raise SystemExit("未获取到任何榜单，保留已有目录")
    watchlist = check_watchlist(watchlist, videos, known, cached_fans, checked)
    values = [v for v in videos.values() if not excluded(v) and v.get("published", 0) > 0 and v.get("duration", 0) >= 1200 and v.get("views", 0) >= 500000 and isinstance(v.get("followers"), int) and v["followers"] >= 0]
    backfill_staff(values)
    backfill_parts(values)
    values = [v for v in values if not excluded(v)]
    values.sort(key=lambda v: v["published"], reverse=True)
    PATH.parent.mkdir(parents=True, exist_ok=True)
    PATH.write_text(json.dumps({"updated": int(time.time()), "section_checked": section_history, "source": "B站热门、全站及分区排行、每周必看、入站必刷、双路相关推荐、慢热观察池及优质UP主合集", "power_up_rotation": rotation + 1, "weekly_next_check": history, "related_checked": explored, "watchlist": watchlist, "videos": values, "follower_failures": failures}, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    added = sum(v["bvid"] not in previous_ids for v in values)
    print(f"历年百大独立新增 {creator_added} 条")
    print(f"本次更新 {accepted} 条，新增 {added} 条，粉丝请求失败 {failures} 次，目录共 {len(values)} 条")

if __name__ == "__main__":
    main()
