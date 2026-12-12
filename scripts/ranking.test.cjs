const test = require('node:test');
const assert = require('node:assert/strict');
const {dailyRanking, quantityFactor, durationFactor, quality} = require('../ranking.js');
const now = Date.parse('2026-12-12T00:35:00+08:00');
const end = Date.parse('2026-12-12T00:00:00+08:00') / 1000;
const start = end - 365 * 86400;
const works = (mid, n) => Array.from({length:n}, (_,i) => ({
  bvid:'BV' + mid + 'v' + i, title:'作品' + i, author:'同名', mid, duration:1200 + i * 100,
  published:start + i, category:'出行', views:500000, followers:100000, parts:1
}));

test('Shanghai date bounds, UID, BV deduplication and six-video minimum', () => {
  const videos = [...works(1,6), ...works(2,5)];
  videos.push({...videos[0]}, {...videos[0], bvid:'BVoutside', published:start-1},
    {...videos[0], bvid:'BVtoday', published:end}, {...videos[0], bvid:'BVshort', duration:1199});
  const data = dailyRanking({videos}, now);
  assert.equal(data.start, start);
  assert.equal(data.end, end);
  assert.deepEqual(data.rows.map(r=>[r.mid,r.count]), [['1',6]]);
});
test('mean uses every upload, top five use quality without age decay', () => {
  const videos = works(1, 7);
  videos[0].duration = 3600;
  videos[6].published = end-1;
  videos[6].parts = 2;
  const row = dailyRanking({videos}, now).rows[0];
  assert.equal(row.mean, videos.reduce((s,v)=>s+quality(v),0)/7);
  assert.deepEqual(row.top.map(v=>v.title), ['作品0','作品5','作品4','作品3','作品2']);
  assert.equal(row.score, row.mean * quantityFactor(7));
  assert.equal(quality(videos[0]), quality({...videos[0],published:end-1}));
});
test('rapidly diminishing bonus', () => {
  assert.deepEqual([6,9,12].map(quantityFactor), [1,1.1,1.15]);
  assert.ok(quantityFactor(60) < 1.2 && quantityFactor(60) > 1.19);
});

test('duration includes rejected shorts, preserves five works and leaves incomplete creators unranked', () => {
  const {withDurations, durationFactor} = require('../ranking.js');
  const videos = [...works(1,6), ...works(2,6), ...works(3,6)];
  const base = dailyRanking({videos}, now);
  const ranked = withDurations(base, [{start, end, results: {
    1: {uploads: 30, seconds: 18000, shorts: 24},
    2: {uploads: 6, seconds: 8700, shorts: 0}
  }}]);
  assert.deepEqual(ranked.rows.map(r=>r.mid), ['2','1']);
  assert.equal(ranked.pending[0].mid,'3');
  const one = ranked.rows[1];
  assert.equal(one.averageSeconds, 600);
  assert.equal(one.score, one.mean * one.factor * (2/3));
  assert.deepEqual(one.top,base.rows.find(r=>r.mid==='1').top);
  assert.equal(durationFactor(1200),1);
  assert.equal(durationFactor(2400),4/3);
  assert.throws(()=>withDurations(base,[{start:0,end,results:{}}]));
});


test('exclude compilations from the creator ranking but retain individual episodes', () => {
  const v = works(1, 6);
  v[0].title = '一口气2小时看完全剧';
  assert.equal(dailyRanking({videos:v}, now).rows.length, 0);
  v[0].title = '全系列第一期';
  assert.equal(dailyRanking({videos:v}, now).rows.length, 1);
});

test('celebrity videos get reduced weight across categories and in creator rankings', () => {
  const {celebrityFactor} = require('../ranking.js');
  assert.equal(celebrityFactor({mid:3670216,category:'日常'}),0.12);
  assert.equal(celebrityFactor({mid:123,category:'明星综合'}),0.12);
  assert.equal(celebrityFactor({mid:123,category:'综艺'}),1);
  const base = works(1, 6);
  const star = base.map(v=>({...v, mid:3670216}));
  const normal = dailyRanking({videos:base}, now).rows[0];
  const adjusted = dailyRanking({videos:star}, now).rows[0];
  assert.ok(Math.abs(adjusted.score / normal.score - 0.12) < 1e-12);
  assert.equal(adjusted.top.length,5);
});

test('duration cap precedes part division and collection penalty applies only once', () => {
  const v = works(1, 8);
  for (const item of v) item.duration = 10800;
  v[1].duration = 36000;
  v[2].duration = 36000;
  v[2].parts = 2;
  v[3].title = '10 小时纯享，完整读懂《金刚经》';
  v[4].title = '第一季（1一10 集完整版）一次性看过瘾';
  v[5].title = '第十一集完整版';
  v[6].title = '第一季（1-10 集完整版）';
  v[7].title = '独立访谈完整版';
  dailyRanking({videos:v},now);
  for (const i of [1,5,7]) assert.equal(quality(v[i]),quality(v[0]));
  assert.equal(quality(v[2]),quality(v[0])/2);
  for (const i of [3,4,6]) assert.ok(Math.abs(quality(v[i])/quality(v[0]) - 0.12)<1e-10);
  assert.equal(durationFactor(36000),durationFactor(10800));
});
