"""Merge a scan checkpoint into the current shard after category repairs."""
import json
import sys
from pathlib import Path

from categories import resolve_category
from collect import excluded


def merge(latest, scan):
    merged = {v["bvid"]: v for v in latest.get("videos", [])}
    for item in scan["videos"]:
        existing = merged.setdefault(item["bvid"], item)
        if not resolve_category(existing) and resolve_category(item):
            existing["category"] = resolve_category(item)
    progress = {**latest.get("progress", {}), **scan["progress"]}
    videos = [v for v in merged.values() if not excluded(v)]
    return {**latest, "progress": progress, "videos": videos,
            "updated": max(latest.get("updated", 0), scan["updated"])}


if __name__ == "__main__":
    target = Path(sys.argv[1])
    current = json.loads(target.read_text(encoding="utf-8")) if target.exists() else {}
    result = merge(current, json.loads(Path("history-result.json").read_text(encoding="utf-8")))
    target.write_text(json.dumps(result, ensure_ascii=False, separators=(",", ":")) + "\n",
                      encoding="utf-8")
