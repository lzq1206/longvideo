"""Backfill empty `category` fields across data/videos.json and data/history-*.json."""
import argparse
import json
import pathlib
import sys
import time

from categories import lookup_category_by_search, resolve_category

ROOT = pathlib.Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def save_json(path, data):
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(
        json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n",
        encoding="utf-8",
    )
    tmp.replace(path)


def main():
    parser = argparse.ArgumentParser(description="Backfill empty video categories in data/*.json")
    parser.add_argument("--file", help="Optional single target JSON path (e.g. data/history-0.json)")
    parser.add_argument("--limit", type=int, default=600, help="Max API lookups per run (0 = unlimited)")
    parser.add_argument("--delay", type=float, default=0.6, help="Seconds between API requests")
    args = parser.parse_args()

    if args.file:
        target = pathlib.Path(args.file)
        if not target.is_absolute():
            target = ROOT / target
        paths = [target] if target.exists() else []
    else:
        paths = [DATA_DIR / "videos.json", *sorted(DATA_DIR.glob("history-*.json"))]
        paths = [p for p in paths if p.exists()]

    if not paths:
        print("未找到目标数据文件。", file=sys.stderr)
        return

    docs = {p: load_json(p) for p in paths}

    known = {}
    for p in sorted(DATA_DIR.glob("*.json")):
        doc = docs[p] if p in docs else load_json(p)
        for v in doc.get("videos", []):
            cat = resolve_category(v)
            if cat and v.get("bvid"):
                known[v["bvid"]] = cat

    reused = 0
    missing_bvids = []
    seen_missing = set()
    for p, doc in docs.items():
        changed = False
        for v in doc.get("videos", []):
            if not v.get("category"):
                bvid = v.get("bvid", "")
                if bvid in known:
                    v["category"] = known[bvid]
                    reused += 1
                    changed = True
                elif bvid and bvid not in seen_missing:
                    seen_missing.add(bvid)
                    missing_bvids.append(bvid)
        if changed:
            save_json(p, doc)

    print(f"Pass 1 (跨文件复用): 补齐 {reused} 条，剩余待查 {len(missing_bvids)} 条", flush=True)
    if not missing_bvids:
        return

    target_bvids = missing_bvids if args.limit <= 0 else missing_bvids[: args.limit]
    resolved_map = {}
    failures = 0

    def flush_updates():
        if not resolved_map:
            return 0
        updated_count = 0
        for p, doc in docs.items():
            changed = False
            for v in doc.get("videos", []):
                bvid = v.get("bvid")
                if not v.get("category") and bvid in resolved_map:
                    v["category"] = resolved_map[bvid]
                    updated_count += 1
                    changed = True
            if changed:
                save_json(p, doc)
        return updated_count

    for idx, bvid in enumerate(target_bvids, 1):
        try:
            cat = lookup_category_by_search(bvid)
            if cat:
                resolved_map[bvid] = cat
                failures = 0
        except Exception as exc:
            failures += 1
            print(f"[{idx}/{len(target_bvids)}] {bvid} 查询失败: {exc}", file=sys.stderr, flush=True)
            if any(code in str(exc) for code in ("412", "429", "-352")) or failures >= 8:
                print("触发风控或连续失败，已保存当前进度并提前退出。", file=sys.stderr, flush=True)
                break
        if idx % 50 == 0:
            saved = flush_updates()
            print(f"进度 {idx}/{len(target_bvids)}，累计写入 {saved} 条分类", flush=True)
        time.sleep(args.delay)

    total_saved = flush_updates()
    remaining = sum(
        1 for doc in docs.values() for v in doc.get("videos", []) if not v.get("category")
    )
    print(f"Pass 2 完成：本次补齐 {total_saved} 条，目标文件仍空分类 {remaining} 条", flush=True)


if __name__ == "__main__":
    main()
