import asyncio
from unittest import TestCase
from unittest.mock import AsyncMock, Mock
from creator_durations import scan, seconds


class AllSubmissions(TestCase):
    def test_public_uploads(self):
        rows = [{'bvid': str(i), 'created': 150, 'length': '00:30', 'play': 1000, 'typeid': 250, 'title': f'短片{i}'}
                for i in range(30)]
        rows[0].update(created=200)
        rows[1].update(created=99)
        rows[2].update(created=100, length='01:02:03', play=600000)
        def page(items):
            return {'page': {'count': 31}, 'list': {'vlist': items}}
        api = Mock()
        api.get_videos = AsyncMock(side_effect=[page(rows), page([rows[2],
            {'bvid': '30', 'created': 100, 'length': '20:00', 'play': '--', 'typeid': 228, 'title': '长片'}])])
        result = asyncio.run(scan(api, 100, 200, 0))
        self.assertEqual({k: v for k, v in result.items() if k != 'videos'}, {
            'unavailable': 0, 'uploads': 29, 'seconds': 27*30+3723+1200, 'shorts': 27})
        self.assertEqual(len(result['videos']), 29)
        by_bv = {v['bvid']: v for v in result['videos']}
        self.assertEqual(by_bv['2'], {'bvid': '2', 'title': '短片2', 'duration': 3723, 'views': 600000, 'category': '出行'})
        self.assertEqual(by_bv['30'], {'bvid': '30', 'title': '长片', 'duration': 1200, 'views': 0, 'category': '人文历史'})
        self.assertEqual(seconds('90:20'), 5420)

    def test_missing_page_is_not_a_full_sample(self):
        api = Mock()
        api.get_videos = AsyncMock(return_value={'page': {'count': 90}, 'list': {'vlist': [
            {'created': 150, 'bvid': 'BV1', 'length': '1:20'}]}})
        with self.assertRaises(ValueError):
            asyncio.run(scan(api, 100, 200, 0))
