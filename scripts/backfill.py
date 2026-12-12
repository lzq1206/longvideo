"""Manual audit and import of eligible public submissions by selected Power Up creators."""
import asyncio
import json
import time
from pathlib import Path

from bilibili_api import user, video
from categories import resolve_category
from collect import PATH, excluded, fetch
import sys


def seconds(length):
    result = 0
    for part in length.split(":"):
        result = result * 60 + int(part)
    return result


async def scan(mid, catalog, progress):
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
                row_typeid = row.get("typeid")
                row_cat = resolve_category(row, typeid=row_typeid)
                if bvid in catalog or excluded({**row, "category": row_cat}):
                    continue
                if isinstance(row.get("play"), int) and row["play"] < 500000:
                    continue
                if row.get("length") and seconds(row["length"]) < 1200:
                    continue
                try:
                    await asyncio.sleep(0.8)
                    item = await video.Video(bvid=bvid).get_info()
                    category = resolve_category(item, fallback=row_cat, typeid=row_typeid)
                    if item["owner"]["mid"] != mid or excluded({**item, "category": category}):
                        continue
                    views = item["stat"]["view"]
                    if views < 500000 or item["duration"] < 1200:
                        continue
                    if followers is None:
                        followers = fetch(f"https://api.bilibili.com/x/relation/stat?vmid={mid}")["follower"]
                    catalog[bvid] = dict(bvid=bvid, title=item["title"], cover=item["pic"], 
                                         author=item["owner"]["name"], mid=mid, category=category]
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
        progress[str(mid)] = dict(scanned=len(seen), expected=expected, unresolved=missing,
                                  added=added, complete=False)
        print(f"UID {mid}: scanned {len(seen)}/{expected}, added {added}, unresolved {missing}", flush=True)
    return len(seen) == expected and not missing


async def main():
    shard = int(sys.argv[1])
    roster = json.loads((PATH.parents[1] / "scripts/power_up.json").read_text(encoding="utf-8"))
    selected = [r for r in roster if r["mid"] % 4 == shard]
    selected.sort(key=lambda r: r["mid"] != 3816626)
    target = PATH.with_name(f"history-{shard}.json")
    archive = json.loads(target.read_text(encoding="utf-8")) if target.exists() else {}
    progress = archive.setdefault("progress", {})
    catalog = {v["bvid"]: v for v in archive.get("videos", [])}
    base = set()
    for path in (PATH, PATH.with_name("archive.json")):
        for v in json.loads(path.read_text(encoding="utf-8"))["videos"]:
            if v["bvid"] not in catalog:
                base.add(v["bvid"])
                catalog[v["bvid"]] = v
    for creator in selected:
        mid = creator["mid"]
        if progress.get(str(mid), {}).get("complete"):
            continue
        complete = await scan(mid, catalog, progress)
        progress[str(mid)]["complete"] = complete
        archive["videos"] = [v for k, v in catalog.items() if k not in base]
        archive["updated"] = int(time.time())
        output = Path("history-result.json")
        tmp = output.with_suffix(".tmp")
        tmp.write_text(json.dumps(archive, ensure_ascii=False, separators=(",", ":")) + "\n",
                       encoding="utf-8")
        tmp.replace(output)
    print("Completed", sum(x["complete"] for x in progress.values()), "of", len(selected))


if __name__ == "__main__":
    asyncio.run(main())
