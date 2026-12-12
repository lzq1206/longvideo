"""Offline regression tests. Run with python -m unittest discover -s scripts."""
import asyncio
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, Mock, patch

import collect
import repair
from categories import category_index, resolve_category


class Categories(unittest.TestCase):
    def test_resolve(self):
        self.assertEqual(resolve_category({"tid": "228", "tname": ""}), "人文历史")
        self.assertEqual(resolve_category({"typeid": "17", "category": "未分类"}), "单机游戏")
        self.assertEqual(resolve_category({"tname_v2": "出行"}), "出行")
        self.assertEqual(resolve_category({"tid": 99999}), "")

    def test_duplicate(self):
        previous = {"bvid": "B", "category": ""}
        index = category_index([{"videos": [{"bvid": "B", "category": "校园学习"}, previous]}])
        collect.merge_metadata({"bvid": "B", "videos": 3}, previous, index)
        self.assertTrue(collect.excluded(previous))
        self.assertEqual(previous["parts"], 3)
        collect.merge_metadata({"bvid": "B", "tid": 17}, previous, index)
        self.assertTrue(collect.excluded({**previous, "title": "版本前瞻"}))

    def test_idempotent_replay(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "videos.json"
            answers = Path(folder) / "answers.json"
            answers.write_text(json.dumps({"B": "音乐", "C": "出行"}))
            path.write_text(json.dumps({"updated": 1, "videos": [
                {"bvid": "B", "category": "数码"}, {"bvid": "C", "category": ""}]}))
            with patch.object(repair, "PATH", path):
                repair.apply([answers])
                original = path.read_bytes()
                repair.apply([answers])
            self.assertEqual(original, path.read_bytes())
            self.assertEqual([v["category"] for v in json.loads(original)["videos"]], ["数码", "出行"])


class History(unittest.TestCase):
    def test_resume(self):
        with patch.dict(sys.modules, {"bilibili_api": Mock()}):
            import backfill
        pages = []

        async def videos(pn, ps):
            pages.append(pn)
            if pn == 3 and len(pages) == 3:
                raise RuntimeError("interrupted")
            rows = [{"bvid": str(i), "play": 0, "typeid": "228"}
                    for i in range((pn-1)*ps, min(65, pn*ps))]
            return {"page": {"count": 65}, "list": {"vlist": rows}}

        progress = {}
        catalog = {"0": {"mid": 1, "followers": 20}}
        with patch.object(backfill.user, "User") as user, patch.object(asyncio, "sleep", AsyncMock()):
            user.return_value.get_videos = videos
            self.assertFalse(asyncio.run(backfill.scan(1, catalog, progress)))
            self.assertEqual(progress["1"]["next_page"], 3)
            self.assertTrue(asyncio.run(backfill.scan(1, catalog, progress)))
            self.assertEqual(pages, [1, 2, 3, 1, 3])
            self.assertEqual(catalog["0"]["category"], "人文历史")
            progress["1"].update(first="changed", next_page=3)
            self.assertTrue(asyncio.run(backfill.scan(1, catalog, progress)))
            self.assertEqual(pages[-3:], [1, 2, 3])

    def test_preserve_concurrent_repair(self):
        from merge_history import merge
        old = {"videos": [{"bvid": "B", "category": "数码"}]}
        scan = {"videos": [{"bvid": "B", "category": ""}, {"bvid": "C", "category": "出行"}],
                "updated": 2, "progress": {"1": {"next_page": 2}}}
        result = merge(old, scan)
        self.assertEqual([v["category"] for v in result["videos"]], ["数码", "出行"])
        self.assertEqual(merge(result, scan), result)

class CreatorFallback(unittest.TestCase):
    def test_no_pinned_video(self):
        rows = [{"owner": {"mid": 7}}, {"owner": {"mid": 42}}]
        with patch.object(collect, "fetch", side_effect=[
            {"list": []}, RuntimeError("53016"), {"list": rows}
        ]) as fetch:
            self.assertEqual(collect.creator_videos(42, 0, ["BV1pZ4y1r7uz"]), [rows[1]])
            self.assertTrue(fetch.call_args.args[0].endswith("bvid=BV1pZ4y1r7uz"))

    def test_official_short_film_is_not_a_walkthrough(self):
        self.assertEqual(resolve_category({"tid": 256}), "短片")
        self.assertFalse(collect.excluded({"tid": 256, "title": "旅行短片"}))
        self.assertTrue(collect.excluded({"tid": 17, "title": "游戏攻略"}))
        self.assertTrue(collect.excluded({"tid": 267, "title": "专辑回顾"}))
        self.assertEqual(resolve_category({"tid": 85}), "小剧场")
        self.assertEqual(resolve_category({"tid": 257}), "配音")
        self.assertEqual(resolve_category({"tid": 252}), "仿妆cos")

class Feed(unittest.TestCase):
    def test_replay_concurrent_category_changes(self):
        from merge_feed import merge
        before = {"videos": [{"bvid": "a", "category": ""}, {"bvid": "b", "category": ""}]}
        after = {"videos": [{"bvid": "a", "category": "短片"}, {"bvid": "b", "category": "校园学习"}]}
        feed = {"videos": [{"bvid": "a", "views": 600000}, {"bvid": "b"}, {"bvid": "c"}]}
        result = merge(before, after, feed)
        self.assertEqual(result["videos"], [{"bvid": "a", "views": 600000, "category": "短片"}, {"bvid": "c"}])
        with self.assertRaises(ValueError):
            merge(before, {"videos": []}, feed)
