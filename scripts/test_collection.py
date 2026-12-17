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
            {"list": []}, RuntimeError("53016"), {"items_lists": {}}, {"list": rows}
        ]) as fetch:
            self.assertEqual(collect.creator_videos(42, 0, ["BV1pZ4y1r7uz"]), [rows[1]])
            self.assertTrue(fetch.call_args.args[0].endswith("bvid=BV1pZ4y1r7uz"))

    def test_season_fallback_discovers_creator_without_pin(self):
        detail = {"bvid": "BV1HckXzrEGi", "title": "深度纪录片", "duration": 3000,
                  "stat": {"view": 640000}, "owner": {"mid": 42, "name": "UP"}, "tid": 250, "pubdate": 1700000000}
        seasons_resp = {"items_lists": {"seasons_list": [{
            "meta": {"season_id": 1, "total": 1},
            "archives": [{"bvid": "BV1HckXzrEGi", "title": "深度纪录片", "duration": 3000, "stat": {"view": 640000}, "pubdate": 1700000000}]
        }]}}
        with patch.object(collect, "fetch", side_effect=[
            {"list": []}, RuntimeError("53016"), seasons_resp, detail, {"list": []}
        ]), patch.object(collect.time, "sleep"):
            works = collect.creator_videos(42, 0, [])
            self.assertEqual([w["bvid"] for w in works], ["BV1HckXzrEGi"])

    def test_watchlist_promotes_slow_burn_video(self):
        now = 1800000000
        wl = {
            "BV1slow12345": {"published": now - 5 * 86400, "checked": 0},
            "BV1old123456": {"published": now - 40 * 86400, "checked": 0},
        }
        videos = {}
        detail = {
            "bvid": "BV1slow12345", "title": "慢热长片", "pic": "https://i0.hdslb.com/a.jpg",
            "duration": 3000, "stat": {"view": 650000}, "owner": {"mid": 42, "name": "UP"},
            "tid": 250, "pubdate": now - 5 * 86400, "pages": [{"duration": 3000, "part": "P1"}],
        }
        with patch.object(collect, "fetch", side_effect=[detail]), \
                patch.object(collect.time, "time", return_value=now), \
                patch.object(collect.time, "sleep"):
            remaining = collect.check_watchlist(wl, videos, {}, {42: 500000}, {})
        self.assertIn("BV1slow12345", videos)
        self.assertEqual(videos["BV1slow12345"]["views"], 650000)
        self.assertEqual(remaining, {})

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


class ProgrammeFilter(unittest.TestCase):
    def test_official_and_reposted_programmes(self):
        for record in [
            {"owner": {"mid": 15773384}},
            {"author": "哔哩哔哩国创"},
            {"mid": 7584632, "category": "社会·美食·旅行"},
            {"category": "国产剧", "author": "个人账号"},
            {"category": "国产动画"}, {"typeid": "145"}, {"tid": 147},
            {"redirect_url": "https://www.bilibili.com/bangumi/play/ep123"},
            {"title": "中国经典动画（合集）"},
            {"title": "【央视纪录片】《读书的力量》（全5集）精品课"},
        ]:
            with self.subTest(record=record):
                self.assertTrue(collect.excluded(record))

    def test_creator_work(self):
        for category, title in [
            ("动画综合", "火柴人VS动画师 第十一集"),
            ("动漫杂谈", "【番剧饭堂】新番吐槽"),
            ("国产原创相关", "我自制的动画第一集"),
            ("短片", "我和朋友拍了一部电影"),
            ("人文历史", "自制纪录片：故乡"),
        ]:
            self.assertFalse(collect.excluded({"category": category, "title": title}))

    def test_official_account_skipped_before_fetch(self):
        with patch.object(collect, "fetch") as fetch:
            self.assertEqual(collect.creator_videos(15773384, 0), [])
            fetch.assert_not_called()

    def test_no_detail_call_for_programme(self):
        with patch.dict(sys.modules, {"bilibili_api": Mock()}):
            import backfill
        with patch.object(backfill.user, "User") as user, patch.object(asyncio, "sleep", AsyncMock()), \
                patch.object(backfill.video, "Video") as video:
            user.return_value.get_videos = AsyncMock(return_value={
                "page": {"count": 1}, "list": {"vlist": [{"bvid": "B", "typeid": "147"}]}})
            self.assertTrue(asyncio.run(backfill.scan(42, {}, {})))
            video.assert_not_called()


class CompilationFilter(unittest.TestCase):
    def test_collection_titles(self):
        for title in [
            "一口气看完全部剧情",
            "一口气2小时细嗦韩剧",
            "《癫佬外传2》一口气纯享版【AI全民制作人】",
            "一口气追完年度黑马韩剧《现在不是出轨的问题》",
            "《复联5》补课像坐牢？0门槛速通16部电影，15部剧集，让你无缝衔接新剧情！",
            "零门槛看懂《复联5》！两万字讲透《复联4》后33部影视剧！进影院前必看！",
            "映前必看！20分钟《复联5》终极补课！看懂7年前因后果！！",
            "漫威最夯神剧！复联5前必补！万字《洛基》全两季！",
            "详细解说《浴血黑帮》1-5季！这部高分英剧神作一次看爽！",
            "西方教会大分裂（总集篇）",
            "食界大厂发家史（100分钟合订本）",
            "三季连讲",
            "两季连讲，爆肝60000字！",
            "挑战从上海走回深圳合集版",
            "全部剧情一集看完",
            "48集全",
            "【热门抢先版】终于自由了！都等着吧",
            "【木鱼微剧场】《红楼梦》（全集）",
            "【直播回放】性感理发师在线直播整活首秀",
            "【整蛊专家】 4K独家修复 全网最清晰版本 国语中字 刘德华 周星驰",
            "73分钟看完柯南所有剧情！史上最全时间线整理！",
            "《 地府最强销冠》关于我在地府混的风生水起这件事儿【超长电影版】",
            "复联暴雨末日1-16爽看版（坐好小板凳看电影啦！）",
            "2026年H萌拜年纪 属于你我的二次元春晚",
            "「看原神迎财神」2026原神同人新春会",
            "杰伦没流量？加拿大小哥忍不了！一口气喊66,666次周杰伦",
        ]:
            with self.subTest(title=title):
                self.assertTrue(collect.excluded({"title": title}))
        self.assertTrue(collect.excluded({"category": "直播回放", "title": "普通标题"}))

    def test_padded_multipart_videos(self):
        # P1 < 20 min with huge filler P2
        self.assertTrue(collect.excluded({
            "title": "终于自由了！都等着吧",
            "pages": [{"duration": 810, "part": "抢先版"}, {"duration": 7444, "part": "后续在评论区里"}],
        }))
        # P1 >= 20 min but trailing part is filler/comment-redirect
        self.assertTrue(collect.excluded({
            "title": "普通标题",
            "pages": [{"duration": 1500, "part": "正片"}, {"duration": 5000, "part": "后续在评论区里"}],
        }))
        # Recorded p1_duration < 1200
        self.assertTrue(collect.excluded({"title": "普通标题", "parts": 2, "p1_duration": 810}))
        # Legitimate 2P long video where both parts are genuine long episodes
        self.assertFalse(collect.excluded({
            "title": "深度纪录片",
            "pages": [{"duration": 1800, "part": "上集"}, {"duration": 2100, "part": "下集"}],
        }))

    def test_original_works(self):
        for title in [
            "一口气爬上五千米雪山",
            "一口气了解伊朗经济",
            "万字细嗦《信号》第二季第一期",
            "万字拆解GTA全系列【第一期】",
            "全网最细！40分钟速通Codex！【GenJi深度教程】",
            "细读经典：代价是你的全部人性",
            "火柴人VS动画师 第十一集",
        ]:
            with self.subTest(title=title):
                self.assertFalse(collect.excluded({"title": title}))

    def test_needs_staff_check(self):
        self.assertTrue(collect.needs_staff_check({"category": "搞笑", "title": "羊村（1）"}))
        self.assertTrue(collect.needs_staff_check({"category": "人文历史", "title": "测试", "is_cooperation": True}))
        self.assertFalse(collect.needs_staff_check({"category": "搞笑", "title": "羊村（1）", "staff": 10}))
        self.assertFalse(collect.needs_staff_check({"category": "人文历史", "title": "迷失东京"}))
