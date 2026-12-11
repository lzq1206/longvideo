"""Manual audit and import of eligible public submissions by selected Power Up creators."""
import asyncio
import json
import time

from bilibili_api import user, video
from collect import PATH, POWER_UP, excluded, fetch


def seconds(length):
    result = 0
    for part in length.split(":"):
        result = result * 60 + int(part)
    return result


async def scan(mid, catalog):
    account = user.User(mid)
    seen = set()
    page = 1
    expected = None
    missing = 0
    added = 0
    followers = next((v["followers"] for v in catalog.values() if v["mid"] == mid), None)
    try:
        while expected is None or (page - 1) * 30 < expected:
            await asyncio.sleep(1)
            response = await account.get_videos(pn=page, ps=30)
            expected = response["page"]["count"]
            rows = response["list"]["vlist"]
            if not rows:
                break
            for row in rows:
                bvid = row["bvid"]
                if bvid in seen:
                    continue
                seen.add(bvid)
                if bvid in catalog or excluded(row):
                    continue
                if isinstance(row.get("play"), int) and row["play"] < 500000:
                    continue
                if row.get("length") and seconds(row["length"]) < 1200:
                    continue
                try:
                    await asyncio.sleep(0.8)
                    item = await video.Video(bvid=bvid).get_info()
                    if item["owner"]["mid"] != mid or excluded(item):
                        continue
                    views = item["stat"]["view"]
                    if views < 500000 or item["duration"] < 1200:
                        continue
                    if followers is None:
                        followers = fetch(f"https://api.bilibili.com/x/relation/stat?vmid={mid}")["follower"]
                    catalog[bvid] = dict(bvid=bvid, title=item["title"], cover=item["pic"],
                                         author=item["owner"]["name"], mid=mid, category=item["tname"],
                                         followers=followers, duration=item["duration"], views=views,
                                         published=item["pubdate"], parts=item["videos"])
                    added += 1
                except Exception as exc:
                    missing += 1
                    print(bvid, type(exc).__name__, str(exc)[:80])
                    if missing >= 5:
                        return False
            page += 1
    except Exception as exc:
        print(mid, type(exc).__name__, str(exc)[:120])
        return False
    finally:
        print(f"UID {mid}: scanned {len(seen)}/{expected}, added {added}, unresolved {missing}", flush=True)
    return len(seen) == expected and not missing


async def main():
    snapshot = json.loads(PATH.read_text(encoding="utf-8"))
    catalog = {v["bvid"]: v for v in snapshot["videos"]}
    before = len(catalog)
    completed = 0
    for pair in POWER_UP.values():
        for mid in pair:
            if await scan(mid, catalog):
                completed += 1
    if len(catalog) > before:
        snapshot["videos"] = sorted(catalog.values(), key=lambda v: v["published"], reverse=True)
        snapshot["updated"] = int(time.time())
        PATH.write_text(json.dumps(snapshot, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"Full scans: {completed}/{sum(map(len, POWER_UP.values()))}, added {len(catalog)-before}")


if __name__ == "__main__":
    asyncio.run(main())
