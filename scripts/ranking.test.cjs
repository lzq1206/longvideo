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

test('duration and mean quality include unselected uploads, preserve five works and leave incomplete creators unranked', () => {
  const {withDurations, durationFactor} = require('../ranking.js');
  const v1 = works(1, 6), v2 = works(2, 6), v3 = works(3, 6);
  const videos = [...v1, ...v2, ...v3];
  const base = dailyRanking({videos}, now);
  const shorts = Array.from({length: 24}, (_, i) => ({
    bvid: 'BV1s' + i, title: '短片' + i, duration: 387, views: 50000, category: '出行'
  }));
  const all1 = [...v1.map(v => ({bvid: v.bvid, title: v.title, duration: v.duration, views: v.views, category: v.category})), ...shorts];
  const all2 = v2.map(v => ({bvid: v.bvid, title: v.title, duration: v.duration, views: v.views, category: v.category}));
  const sec1 = all1.reduce((s, v) => s + v.duration, 0);
  const sec2 = all2.reduce((s, v) => s + v.duration, 0);
  const ranked = withDurations(base, [{start, end, results: {
    1: {uploads: 30, seconds: sec1, shorts: 24, videos: all1},
    2: {uploads: 6, seconds: sec2, shorts: 0, videos: all2},
    3: {uploads: 6, seconds: sec2, shorts: 0} // missing videos and allMean -> stays pending
  }}]);
  assert.deepEqual(ranked.rows.map(r=>r.mid), ['2','1']);
  assert.equal(ranked.pending[0].mid,'3');
  const one = ranked.rows[1];
  const two = ranked.rows[0];
  const base1 = base.rows.find(r=>r.mid==='1');
  const base2 = base.rows.find(r=>r.mid==='2');
  assert.equal(one.videos, undefined);
  assert.ok(one.mean < base1.mean);
  assert.equal(one.allMean, one.mean);
  assert.ok(Math.abs(two.mean - base2.mean) < 1e-12);
  assert.equal(one.score, one.mean * one.factor * one.lengthFactor);
  assert.deepEqual(one.top, base1.top);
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
  v[4].title = '第一季（1一10 集完整版）';
  v[5].title = '第十一集完整版';
  v[6].title = '第一季（1-10 集完整版）';
  v[7].title = '独立访谈完整版';
  dailyRanking({videos:v},now);
  for (const i of [1,5,7]) assert.equal(quality(v[i]),quality(v[0]));
  assert.ok(Math.abs(quality(v[2]) - quality(v[0]) / Math.SQRT2) < 1e-12);
  for (const i of [3,4,6]) assert.ok(Math.abs(quality(v[i])/quality(v[0]) - 0.12)<1e-10);
  assert.equal(durationFactor(36000),durationFactor(10800));
});

test('exclude 一口气 binge variants and multi-work recap/speedrun compilations', () => {
  const {eligibleVideos} = require('../ranking.js');
  const blocked = [
    '《癫佬外传2》一口气纯享版【AI全民制作人】',
    '一口气追完年度黑马韩剧《现在不是出轨的问题》',
    '《复联5》补课像坐牢？0门槛速通16部电影，15部剧集，让你无缝衔接新剧情！',
    '零门槛看懂《复联5》！两万字讲透《复联4》后33部影视剧！进影院前必看！',
    '映前必看！20分钟《复联5》终极补课！看懂7年前因后果！！',
    '第一季（1一10 集完整版）一次性看过瘾',
    '详细解说《浴血黑帮》1-5季！这部高分英剧神作一次看爽！',
    '西方教会大分裂（总集篇）',
    '食界大厂发家史（100分钟合订本）',
    '漫威最夯神剧！复联5前必补！万字《洛基》全两季！',
    '【热门抢先版】终于自由了！都等着吧',
    '【木鱼微剧场】《红楼梦》（全集）',
    '【直播回放】性感理发师在线直播整活首秀',
    '【整蛊专家】 4K独家修复 全网最清晰版本 国语中字 刘德华 周星驰',
    '73分钟看完柯南所有剧情！史上最全时间线整理！',
    '《 地府最强销冠》关于我在地府混的风生水起这件事儿【超长电影版】',
    '复联暴雨末日1-16爽看版（坐好小板凳看电影啦！）',
    '2026年H萌拜年纪 属于你我的二次元春晚',
    '「看原神迎财神」2026原神同人新春会',
    '杰伦没流量？加拿大小哥忍不了！一口气喊66,666次周杰伦',
  ];
  const kept = [
    '一口气爬上五千米雪山',
    '一口气了解伊朗经济',
    '万字细嗦《信号》第二季第一期',
    '万字拆解《GTA》全系列【第一期】',
    '全网最细！40分钟速通Codex！【GenJi深度教程】',
  ];
  const base = {author:'UP', mid:1, duration:2400, published:end-3600, category:'影视杂谈', views:600000, followers:100000, parts:1};
  const videos = [
    ...blocked.map((title, i) => ({...base, bvid: 'BVtest' + i, title})),
    {...base, bvid: 'BVlive', title: '普通标题', category: '直播回放'},
    {...base, bvid: 'BVpad1', title: '普通短剧', parts: 2, duration: 8254, p1_duration: 810},
    {...base, bvid: 'BVpad2', title: '普通短剧二', parts: 2, duration: 8254, padded_part: true},
    ...kept.map((title, i) => ({...base, bvid: 'BVkeep' + i, title})),
  ];
  const result = eligibleVideos({videos}).map(v => v.title);
  assert.deepEqual(result, kept);
});

test('small-creator breakout outranks big-creator mediocre upload and rarity weights stay bounded', () => {
  const v = works(1, 6);
  const bigMediocre = {...v[0], bvid: 'BVbig', mid: 10, followers: 10000000, views: 500000, duration: 2400, category: '出行'};
  const smallHit = {...v[0], bvid: 'BVsmall', mid: 11, followers: 100000, views: 5000000, duration: 2400, category: '出行'};
  dailyRanking({videos: [...v, bigMediocre, smallHit]}, now);
  assert.ok(smallHit.topicWeight <= 1.5 && smallHit.creatorWeight <= 1.3);
  assert.ok(quality(smallHit) > quality(bigMediocre) * 1.8);
});

test('varietyFactor divides multi-person and numbered variety shows by staff count or default 4', () => {
  const {varietyFactor} = require('../ranking.js');
  assert.equal(varietyFactor({title: '羊村第五季（1）：启动篇', category: '搞笑', staff: 10}), 1 / 10);
  assert.equal(varietyFactor({title: '99%的人过不了第一关！！《下一个是谁6》05', category: '日常', staff: 7}), 1 / 7);
  assert.equal(varietyFactor({title: '贱谍过家家（5）', category: '搞笑'}), 1 / 4);
  assert.equal(varietyFactor({title: '说的什么玩意？（2）', category: '搞笑'}), 1 / 4);
  assert.equal(varietyFactor({title: '戏耍小潮院长', category: '日常', staff: 5}), 1 / 5);
  assert.equal(varietyFactor({title: '迷失东京', category: '出行', staff: 2}), 1);
  assert.equal(varietyFactor({title: '深度科普（1）', category: '人文历史'}), 1);
});

test('timeFactor is separated from quality and boosts newly updated videos', () => {
  const {timeFactor, recommendScore} = require('../ranking.js');
  const v = works(1, 6);
  v[0].published = end;
  v[1].published = end - 86400;
  v[2].published = end - 3 * 86400;
  v[3].published = end - 7 * 86400;
  v[4].published = end - 30 * 86400;
  v[5].published = end - 365 * 86400;
  const nowMs = end * 1000;
  dailyRanking({videos: works(1, 6)}, now);
  // Assign weights on a fresh copy via eligibleVideos + dailyRanking
  const sample = v.map(x => ({...x, duration: 2400, published: end - 100}));
  dailyRanking({videos: sample}, now);
  const t0 = timeFactor(v[0], nowMs);
  const t1 = timeFactor(v[1], nowMs);
  const t3 = timeFactor(v[2], nowMs);
  const t7 = timeFactor(v[3], nowMs);
  const t30 = timeFactor(v[4], nowMs);
  const t365 = timeFactor(v[5], nowMs);
  assert.ok(Math.abs(t0 - 2.5) < 1e-12);
  assert.ok(t1 > 2.0 && t3 > 1.5 && t7 > 1.1);
  assert.ok(t0 > t1 && t1 > t3 && t3 > t7 && t7 > t30 && t30 > t365 && t365 > 0.08);
  assert.ok(t1 / t30 > 3.5);
  assert.equal(recommendScore(sample[0], nowMs), quality(sample[0]) * timeFactor(sample[0], nowMs));
  assert.equal(quality(sample[0]), quality({...sample[0], published: end - 365 * 86400}));
});
