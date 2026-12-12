"""Replay a successful collection over simultaneous category-only updates."""
import json
from pathlib import Path

from collect import PATH, excluded


def merge(base, latest, collected):
    # Only accept category edits to the feed while the collector was running.
    # Preserve unrelated manual changes by refusing to replace their snapshot.
    def without_categories(doc):
        return {**doc, "videos": [{k: v for k, v in row.items() if k != "category"}
                                  for row in doc["videos"]]}

    if without_categories(base) != without_categories(latest):
        raise ValueError("采集期间片单有其他变更，保留远端版本")
    changes = {after["bvid"]: after["category"]
               for before, after in zip(base["videos"], latest["videos"])
               if after.get("category") and before.get("category") != after["category"]}
    for item in collected["videos"]:
        if item["bvid"] in changes:
            item["category"] = changes[item["bvid"]]
    collected["videos"] = [v for v in collected["videos"] if not excluded(v)]
    return collected


if __name__ == "__main__":
    def read(path):
        return json.loads(Path(path).read_text(encoding="utf-8"))

    result = merge(read("feed-base.json"), read(PATH), read("feed-result.json"))
    PATH.write_text(json.dumps(result, ensure_ascii=False, separators=(",", ":")) + "\n",
                    encoding="utf-8")
