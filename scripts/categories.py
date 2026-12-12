"""Shared Bilibili category resolution helpers and tid-to-name mapping."""
import json
import urllib.parse
import urllib.request
import uuid

TID_MAP = {
    24: "MAD·AMV", 25: "MMD·3D", 47: "同人·手书", 210: "模玩·周边", 86: "特摄", 253: "动漫杂谈", 27: "动画综合",
    32: "完结动画", 33: "连载动画", 51: "资讯", 152: "官方延伸", 153: "国产动画", 168: "国产原创相关", 169: "布袋戏", 195: "动态漫·广播剧", 170: "资讯",
    265: "AI音乐", 266: "音乐粉丝饭拍", 267: "电台", 28: "原创音乐", 31: "翻唱", 30: "VOCALOID·UTAU", 59: "演奏", 193: "MV", 29: "音乐现场", 130: "音乐综合", 243: "乐评盘点", 244: "音乐教学", 194: "电音", 192: "说唱",
    20: "宅舞", 198: "街舞", 199: "明星舞蹈", 200: "国风舞蹈", 154: "舞蹈综合", 156: "舞蹈教程", 255: "颜值·网红舞",
    17: "单机游戏", 171: "电子竞技", 172: "手机游戏", 65: "网络游戏", 173: "桌游棋牌", 121: "GMV", 136: "音游", 19: "MUGEN", 256: "短片",
    201: "科学科普", 124: "社科·法律·心理", 228: "人文历史", 207: "财经商业", 208: "校园学习", 209: "职业职场", 229: "设计·创意", 122: "野生技能协会",
    95: "数码", 230: "软件应用", 231: "计算机技术", 232: "科工机械", 233: "极客DIY",
    235: "篮球", 249: "足球", 164: "健身", 236: "竞技体育", 237: "运动文化", 238: "运动综合",
    245: "赛车", 246: "改装玩车", 247: "新能源车", 248: "房车", 240: "摩托车", 227: "购车攻略", 176: "汽车生活", 258: "汽车知识科普",
    138: "搞笑", 250: "出行", 251: "三农", 239: "家居房产", 161: "手工", 162: "绘画", 21: "日常", 254: "亲子", 252: "仿妆cos",
    76: "美食制作", 212: "美食侦探", 213: "美食测评", 214: "田园美食", 215: "美食记录",
    218: "喵星人", 219: "汪星人", 220: "动物二创", 221: "野生动物", 222: "小宠异宠", 75: "动物综合", 223: "汽车",
    22: "鬼畜调教", 26: "音MAD", 126: "人力VOCALOID", 216: "鬼畜剧场", 127: "教程演示",
    157: "美妆护肤", 158: "穿搭", 159: "时尚潮流",
    203: "热点", 204: "环球", 205: "社会", 206: "综合",
    71: "综艺", 241: "娱乐杂谈", 242: "娱乐粉丝创作", 262: "CP安利", 263: "颜值安利", 264: "娱乐资讯", 137: "明星综合",
    182: "影视杂谈", 183: "影视剪辑", 85: "小剧场", 184: "预告·资讯", 260: "影视整活", 257: "配音", 261: "影视综合", 259: "AI影像",
    177: "纪录片", 37: "人文·历史", 178: "科学·探索·自然", 179: "军事", 180: "社会·美食·旅行",
    147: "国产电影", 145: "欧美电影", 146: "日本电影", 83: "其他国家", 185: "国产剧", 187: "海外剧",
}

_SEARCH_HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/131.0 Safari/537.36",
    "Referer": "https://search.bilibili.com/",
    "Cookie": f"buvid3={uuid.uuid4().hex.upper()}infoc",
}


ALIASES = {"手办·模玩": "模玩·周边", "短片·手书": "同人·手书", "粉丝创作": "娱乐粉丝创作", "爬宠": "小宠异宠"}


def resolve_category(item, fallback="", typeid=None):
    if isinstance(item, dict):
        for key in ("category", "tname", "tname_v2", "typename"):
            val = item.get(key)
            if isinstance(val, str) and val.strip() not in ("", "未分类", "其他", "未知"):
                return ALIASES.get(val.strip(), val.strip())
        for tid_key in ("tid", "typeid"):
            tid = item.get(tid_key)
            if isinstance(tid, str) and tid.isdecimal():
                tid = int(tid)
            if isinstance(tid, int) and tid in TID_MAP:
                return TID_MAP[tid]
    if isinstance(typeid, str) and typeid.isdecimal():
        typeid = int(typeid)
    if isinstance(typeid, int) and typeid in TID_MAP:
        return TID_MAP[typeid]
    if isinstance(fallback, str) and fallback.strip():
        return fallback.strip()
    return ""


def lookup_category_by_search(bvid, timeout=15):
    url = (
        "https://api.bilibili.com/x/web-interface/search/type"
        f"?search_type=video&keyword={urllib.parse.quote(bvid)}"
    )
    req = urllib.request.Request(url, headers=_SEARCH_HEADERS)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        payload = json.load(resp)
    if payload.get("code") != 0:
        raise RuntimeError(f"search/type 返回错误: {payload.get('code')} {payload.get('message', '')}")
    for row in payload.get("data", {}).get("result") or []:
        if row.get("bvid") == bvid:
            name = (row.get("typename") or "").strip()
            if name:
                return name
            tid = row.get("typeid")
            if isinstance(tid, str) and tid.isdigit():
                tid = int(tid)
            if isinstance(tid, int) and tid in TID_MAP:
                return TID_MAP[tid]
    return ""


def category_index(groups):
    """Prefer non-empty values even if a newer copy lost its category."""
    index = {}
    for group in groups:
        for row in group["videos"]:
            cat = resolve_category(row)
            if cat and row.get("bvid"):
                index[row["bvid"]] = cat
    return index
