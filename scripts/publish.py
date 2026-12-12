"""Merge the rolling feed and independent historical imports at publication."""
import json
from pathlib import Path

from categories import category_index
from collect import PATH, excluded, is_program

snapshot = json.loads(PATH.read_text(encoding="utf-8"))
archive = json.loads(PATH.with_name("archive.json").read_text(encoding="utf-8"))
videos = {}
histories = [json.loads(path.read_text(encoding="utf-8"))
             for path in sorted(PATH.parent.glob("history-*.json"))]
groups = (*histories, archive, snapshot)
known = {}
for path in sorted(Path(__file__).parent.glob("manual-categories*.json")):
    known.update(json.loads(path.read_text(encoding="utf-8")))
known.update(category_index(groups))
# A duplicate in another shard may have lost its programme metadata.
programs = {v["bvid"] for group in groups for v in group["videos"] if is_program(v)}
print("排除非 UP 主创作的正片", len(programs))
for group in groups:
    for video in group["videos"]:
        if video["bvid"] in programs:
            continue
        video["category"] = known.get(video["bvid"], "")
        if video["duration"] >= 1200 and video["views"] >= 500000 and not excluded(video):
            videos[video["bvid"]] = video

snapshot["videos"] = sorted(videos.values(), key=lambda v: v["published"], reverse=True)
snapshot["updated"] = max(group.get("updated", 0) for group in (*histories, archive, snapshot))
Path("_site/data/videos.json").write_text(
    json.dumps(snapshot, ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
)
