"""Look up missing BVs in batches, then replay verified answers on fresh data."""
import argparse
import asyncio
import json
import time
import zlib
from pathlib import Path

from categories import TID_MAP, category_index, lookup_category_by_search, resolve_category
from collect import PATH, is_program


def documents():
    paths = [*sorted(PATH.parent.glob("history-*.json")), PATH.with_name("archive.json"), PATH]
    return {p: json.loads(p.read_text(encoding="utf-8")) for p in paths if p.exists()}


def apply(files):
    docs = documents()
    known = {}
    for file in files:
        known.update(json.loads(Path(file).read_text(encoding="utf-8")))
    known.update(category_index(docs.values()))
    # Repair only specific BVs confirmed against the detail API, never a whole
    # label: e.g. "短片" may be valid or the legacy, incorrect mapping for 85.
    corrections = json.loads(Path(__file__).with_name("verified-tids.json").read_text(encoding="utf-8"))
    remaining = set()
    for path, doc in docs.items():
        count = 0
        for v in doc["videos"]:
            b = v["bvid"]
            cat = resolve_category(v) or known.get(b)
            if b in corrections:
                former, tid = corrections[b]
                if cat == former:
                    cat = TID_MAP[tid]
            if not cat:
                remaining.add(b)
            elif v.get("category") != cat:
                v["category"] = cat
                count += 1
        if count:
            tmp = path.with_suffix(".tmp")
            tmp.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")) + "\n",
                           encoding="utf-8")
            tmp.replace(path)
        print(path.name, "补齐", count)
    print("剩余未分类 BV", len(remaining))


async def query(shard, shards, limit, delay, output):
    from bilibili_api import video
    docs = documents()
    known = category_index(docs.values())
    for path in Path(__file__).parent.glob("manual-categories*.json"):
        known.update(json.loads(path.read_text(encoding="utf-8")))
    missing = {v["bvid"]: v for doc in docs.values() for v in doc["videos"]
               if v["bvid"] not in known and not is_program(v)}
    queue = sorted(b for b in missing if zlib.crc32(b.encode()) % shards == shard)
    # Change the starting point between runs so unavailable BVs cannot block others.
    if queue:
        offset = int(time.time() // 7200) * 37 % len(queue)
        queue = queue[offset:] + queue[:offset]
    found = {}
    output.write_text("{}")
    failures = 0
    for i, b in enumerate(queue[:limit or None], 1):
        try:
            item = await video.Video(bvid=b).get_info()
            if item.get("bvid") != b:
                raise ValueError("BV mismatch")
            cat = resolve_category(item)
            if not cat:
                await asyncio.sleep(delay)
                cat = lookup_category_by_search(b)
            if cat:
                found[b] = cat
            failures = 0
        except Exception as exc:
            print(b, str(exc)[:120], flush=True)
            failures += 1
            if failures >= 5 or any(k in str(exc) for k in ("412", "429", "-352")):
                break
        if i % 50 == 0:
            output.write_text(json.dumps(found, ensure_ascii=False))
            print(i, "已补齐", len(found), flush=True)
        await asyncio.sleep(delay)
    output.write_text(json.dumps(found, ensure_ascii=False))
    print("待查", len(queue), "本批查到", len(found))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", nargs="*")
    parser.add_argument("--shard", type=int, default=0)
    parser.add_argument("--shards", type=int, default=1)
    parser.add_argument("--limit", type=int, default=220)
    parser.add_argument("--delay", type=float, default=1.0)
    parser.add_argument("--output", type=Path, default=Path("answers.json"))
    args = parser.parse_args()
    if args.apply is not None:
        apply(args.apply)
    else:
        asyncio.run(query(args.shard, args.shards, args.limit, args.delay, args.output))
