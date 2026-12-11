"""Merge the rolling feed and independent historical imports at publication."""
import json
from pathlib import Path

from collect import PATH, excluded

snapshot = json.loads(PATH.read_text(encoding="utf-8"))
archive = json.loads(PATH.with_name("archive.json").read_text(encoding="utf-8"))
videos = {}
for group in (archive, snapshot):
    for video in group["videos"]:
        if video["duration"] >= 1200 and video["views"] >= 500000 and not excluded(video):
            videos[video["bvid"]] = video

snapshot["videos"] = sorted(videos.values(), key=lambda v: v["published"], reverse=True)
snapshot["updated"] = max(snapshot["updated"], archive.get("updated", 0))
Path("_site/data/videos.json").write_text(
    json.dumps(snapshot, ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
)
