'use strict';

const excludedCategories = new Set([
  'AI音乐', '音乐粉丝饭拍', '电台', 'MV', 'VOCALOID·UTAU', '乐评盘点', '原创音乐', '教育', '校园学习', '游戏攻略',
  '演奏', '电音', '翻唱', '职业职场', '说唱', '课程教育', '音乐', '音乐教学',
  '音乐现场', '音乐综合', '直播回放'
]);

const excludedTitle = new RegExp(
  '四六级|考研政治|考研英语|考研数学|肖[四八].{0,12}(?:讲解|带背|分析题|精讲)|' +
  '(?:高考|中考|雅思|托福|公务员|事业编|法考|教资).{0,12}(?:备考|课程|真题|刷题|考点|词汇)|' +
  '公开课|网课|自习室|陪你学习|study\\s*with\\s*me|(?:全套|零基础|从零开始).{0,12}(?:课程|教学|教程)|' +
  '歌单|纯音乐|背景音乐|助眠音乐|音乐合辑|音乐制作人.{0,20}回顾|歌剧老师.{0,12}锐评|' +
  '(?:演唱会|音乐节|音乐会).{0,12}(?:全场|完整版|实录)|(?:首首动听|无损音乐)|' +
  '直播回放|直播录像|首播回放|全场回放|' +
  '(?:4K|蓝光|高清|原盘).{0,10}(?:独家)?修复.{0,20}(?:国语|粤语|中字|完整版|未删减)|' +
  '游戏攻略|通关攻略|通关流程|全结局全剧情流程|(?:通关|收集|玩法|关卡|养成|配队|新手|开荒|保姆级).{0,8}(?:攻略|指南|教学)|' +
  '(?:攻略|指南).{0,8}(?:配队|开荒|通关|养成)|全(?:流程|收集|成就|结局).{0,10}(?:攻略|教程)|阵容搭配|技能加点',
  'i'
);

const compilationTitle = new RegExp(
  '合集|合辑|合刊|合订本|总集篇|大合集|精编版|整合版|全集|抢先版|抢先看|' +
  '超长电影版|超长合集|超长纯享|爽看版|拜年纪|拜年祭|新春会|贺年纪|一口气喊|' +
  '一口气.{0,28}(?:看|追|读|刷|听|讲|说|盘|补|聊|撸|背完|回顾|速通|纯享|完整|连播|小时|分钟|细嗦)|' +
  '(?:[0-9一二三四五六七八九十百]+)\\s*(?:分钟|小时|h).{0,6}(?:看完|讲完|刷完|补完|读完)|' +
  '(?:一|1)次(?:性)?(?:看|刷|读|听|追)(?:完|爽|过瘾|个够|懂)|' +
  '(?:一集|一期|一条视频)(?:看|讲|聊|补|追|刷)完|' +
  '无缝(?:衔接|连接)|' +
  '(?:映前|观前|看前|开播前).{0,10}(?:必看|必补|补课|补完|只需补|前史)|' +
  '(?:终极|极速|快速|零门槛|0门槛).{0,10}(?:补课|补完|速通|看懂)|' +
  '(?:速通|讲透|回顾|补完|补课|串讲|重温|细嗦|解说|盘点).{0,24}(?<!第)(?:[2-9]|[1-9]\\d+|[两二三四五六七八九十百]+)\\s*(?:部(?:电影|影视剧|剧集|作品|番|大片|动画)|季(?:剧|动画|番)?)|' +
  '(?:[0-9一二三四五六七八九十百两]+)集全|全(?:[0-9一二三四五六七八九十百两]+)[季集]|' +
  '(?:整季|全季|全系列).{0,8}(?:连播|看完|解说|完整版|打包|补完|速通)|' +
  '打包(?:看|解说|合集)|(?:全剧|全季|全部剧情).{0,8}(?:看完|解说|连播)|' +
  '(?:[0-9一二三四五六七八九十百两]+)季(?:全|连(?:讲|看|播|刷))|' +
  '(?:第)?[0-9零〇一二三四五六七八九十百两]+[季部]?[-—–~至到]+[0-9零〇一二三四五六七八九十百两]+[季部]',
  'i'
);

const gameCategory = new RegExp("游戏|电竞|电子竞技|手游|网游|单机|主机|桌游|音游|GMV|MUGEN", 'i');
const gamePreview = new RegExp("前瞻|预告|先导片|实机(?:演示|展示|玩法|首曝)|抢先(?:看|试玩|体验)|首曝|首测|试玩|游戏内容介绍|新游速递|新作发布|发布会|直面会|体验服|测试服|爆料|初窥|版本发布|开发者直播|showcase|trailer|preview", 'i');
const crossCategoryPreview = new RegExp("(?:游戏|新游|手游|网游|版本|DLC).{0,16}(?:前瞻|预告|实机演示|发布会|爆料)|前瞻特别节目|游戏直面会|实机玩法初窥|实机演示|新游试玩", 'i');

function isGamePreview(v) {
  return crossCategoryPreview.test(v.title) ||
    (gameCategory.test(v.category) && gamePreview.test(v.title));
}

function topic(v) {
  return v.category || '其他';
}

// The bonus halves after halfLife additional entries and approaches zero.
function rarityWeight(count, bonus, halfLife) {
  return 1 + bonus / (1 + (count - 1) / halfLife);
}

function creatorKey(v) {
  return v.mid > 0 ? String(v.mid) : 'name:' + v.author;
}

// Celebrity accounts retain this adjustment even when their category changes.
const celebrityAccounts = new Set(['3670216']); // TF 家族
const celebrityTopics = new Set(['明星综合', '明星舞蹈', 'CP安利', '颜值安利']);
function celebrityFactor(v) {
  return celebrityAccounts.has(String(v.mid)) || celebrityTopics.has(topic(v)) ? 0.12 : 1;
}

const maxScoredSeconds = 3 * 3600;

// Explicit collections are filtered earlier. Keep ambiguous editions searchable.
function collectionFactor(v) {
  const title = v.title.normalize('NFKC').replace(/[\s\u200b]+/g, '').replace(/(\d)一(?=\d)/g, '$1-');
  const episodes = /(?:第)?[0-9零〇一二三四五六七八九十百两]+[集期季话部回]?[-—–~至到]+[0-9零〇一二三四五六七八九十百两]+[集期季话部回]|(?:^|[^第0-9一二三四五六七八九十百两])[0-9一二三四五六七八九十百两]+[集期话回](?:完整[版篇]|合并版|连播)|全集|全[0-9一二三四五六七八九十百两]+[集期话回]|整季(?:版|连看|完整)|一次性看过瘾/;
  const marathon = /(?:小时|钟头|分钟|[0-9]h)纯享|纯享.{0,10}(?:完整读懂|全本|通读|连播)|(?:全本|整本|全书)(?:精讲|朗读|解读|通读)/i;
  return episodes.test(title) || marathon.test(title) ? 0.12 : 1;
}

const varietyCategories = new Set(['综艺', '搞笑', '日常', '娱乐杂谈', '娱乐粉丝创作', '明星综合', '美食测评']);
const varietyTitle = /羊村|小羊村|羊庄|马家屯|下一个是谁|出发吧少年|谋\s*权\s*篡\s*位|小潮team|团综|综艺|真人秀|捉迷藏|躲猫猫|狼人杀|密室逃脱|大逃脱|谁是卧底|全员|挑战赛|运动会|嘉年华|团建|联欢会|城市大富翁|无间广场|贱谍过家家|躲狗狗|回村的诱惑|惊天动地/i;
const numberedVariety = /[（(]\s*[0-9一二三四五六七八九十①②③④⑤⑥⑦⑧⑨⑩]+\s*[)）]|第[一二三四五六七八九十\d]+季\s*[（(【\[]?\s*\d{1,2}|[》】\]]\s*0?\d{1,2}(?:\s|$|[：:！!？?])|【[^】]{1,12}\s+0?\d{1,2}】/;

function isVariety(v) {
  const cat = topic(v);
  if (cat === '综艺') return true;
  if (varietyTitle.test(v.title || '')) return true;
  return varietyCategories.has(cat) && numberedVariety.test(v.title || '');
}

// Divide multi-person variety show quality by participating staff count (or 4 when staff is unlisted).
function varietyFactor(v) {
  const staff = Number.isSafeInteger(v.staff) && v.staff > 1 ? v.staff : 0;
  if (isVariety(v)) return 1 / (staff > 1 ? staff : 4);
  if (staff > 1 && varietyCategories.has(topic(v))) return 1 / staff;
  return 1;
}

const FORMULA_VERSION = 3;

// Use the whole catalog so searching or filtering cannot inflate a score.
function assignWeights(catalog) {
  const topics = new Map();
  const creators = new Map();
  for (const v of catalog) {
    const key = topic(v);
    const creator = creatorKey(v);
    topics.set(key, (topics.get(key) || 0) + 1);
    creators.set(creator, (creators.get(creator) || 0) + 1);
  }
  for (const v of catalog) {
    const key = topic(v);
    v.topicWeight = rarityWeight(topics.get(key), 0.5, 12) * (gameCategory.test(key) ? 0.12 : 1);
    v.celebrityFactor = celebrityFactor(v);
    v.collectionFactor = collectionFactor(v);
    v.varietyFactor = varietyFactor(v);
    v.creatorCount = creators.get(creatorKey(v));
    v.creatorWeight = rarityWeight(v.creatorCount, 0.3, 4);
    v.partCount = Number.isSafeInteger(v.parts) && v.parts > 0 ? v.parts : null;
  }
  return {topics, creators};
}

const quality = v =>
  Math.sqrt(Math.min(v.duration, maxScoredSeconds) / (v.partCount || 1) / 1200) *
  v.collectionFactor * v.varietyFactor * v.topicWeight * v.creatorWeight * v.celebrityFactor *
  (1 + Math.log1p(v.views / 500000)) *
  (1 + 0.25 * Math.log1p(v.followers / 100000)) *
  (1 + 0.25 * Math.log1p(v.views / Math.max(v.followers, 100000)));

// Time index is decoupled from intrinsic quality and boosts newly updated videos.
function timeFactor(v, now = Date.now()) {
  const days = Math.max(0, (now / 1000 - v.published) / 86400);
  return 0.08 + 0.92 / (1 + days / 14) + 1.5 / (1 + days / 3);
}

function recommendScore(v, now = Date.now()) {
  return quality(v) * timeFactor(v, now);
}

function eligibleVideos(data) {
  return (Array.isArray(data.videos) ? data.videos : []).filter(
    v =>
      !v.padded_part &&
      !(Number.isFinite(v.p1_duration) && v.p1_duration < 1200) &&
      !excludedCategories.has(v.category) &&
      !excludedTitle.test(v.title) &&
      !compilationTitle.test(v.title) &&
      !isGamePreview(v) &&
      v.duration >= 1200 &&
      v.views >= 500000 &&
      Number.isFinite(v.followers) &&
      v.followers >= 0 &&
      Number.isFinite(v.published) &&
      v.published > 0 &&
      /^BV[0-9A-Za-z]+$/.test(v.bvid) &&
      typeof v.title === 'string' &&
      typeof v.author === 'string'
  );
}

// Count only additional works beyond the six required for admission.
// Every three more uploads halve the remaining distance to the 20% cap.
function quantityFactor(n) {
  return 1 + 0.2 * (1 - 2 ** (-(n - 6) / 3));
}

function dailyRanking(data, now = Date.now()) {
  const day = 86400;
  const end = Math.floor((now / 1000 + 28800) / day) * day - 28800;
  const start = end - 365 * day;
  const catalog = [...new Map(eligibleVideos(data).map(v => [v.bvid, v])).values()];
  const {topics, creators} = assignWeights(catalog);
  const byBvid = new Map(catalog.map(v => [v.bvid, v]));
  const followersByMid = new Map();
  const groups = new Map();
  for (const v of catalog) {
    if (v.published < start || v.published >= end || !(v.mid > 0)) continue;
    const id = creatorKey(v);
    if (!groups.has(id)) groups.set(id, []);
    groups.get(id).push(v);
  }
  const rows = [];
  for (const [mid, works] of groups) {
    const count = works.length;
    if (count < 6) continue;
    const latest = works.reduce((a,b) => a.published > b.published ? a : b);
    const author = latest.author;
    followersByMid.set(mid, latest.followers);
    const rated = works.map(v => ({ v, value: quality(v) }));
    const mean = rated.reduce((sum, item) => sum + item.value, 0) / count;
    const factor = quantityFactor(count);
    rated.sort((a,b) => b.value - a.value || a.v.bvid.localeCompare(b.v.bvid));
    const top = rated.slice(0, 5).map(({v, value}) => ({
      bvid: v.bvid, title: v.title, category: v.category, duration: v.duration,
      partCount: v.partCount, cover: v.cover, views: v.views, value
    }));
    rows.push({mid, author, count, mean, factor, score: mean * factor, top});
  }
  rows.sort((a,b) => b.score - a.score || b.mean - a.mean || Number(a.mid) - Number(b.mid));
  rows.forEach((row, i) => { row.rank = i + 1; });
  const board = {start, end, formulaVersion: FORMULA_VERSION, rows};
  Object.defineProperty(board, '_context', {value: {topics, creators, byBvid, followersByMid}});
  return board;
}

function durationFactor(seconds) {
  const capped = Math.min(seconds, maxScoredSeconds);
  return 2 * capped / (capped + 1200);
}

function uploadQuality(upload, row, ctx) {
  if (ctx?.byBvid.has(upload.bvid)) return quality(ctx.byBvid.get(upload.bvid));
  const key = topic(upload);
  const topicCount = ctx?.topics.get(key) || 0;
  const topicWeight = (topicCount > 0 ? rarityWeight(topicCount, 0.5, 12) : 1) * (gameCategory.test(key) ? 0.12 : 1);
  const creatorCount = ctx?.creators.get(row.mid) || row.count;
  const creatorWeight = rarityWeight(creatorCount, 0.3, 4);
  const title = typeof upload.title === 'string' ? upload.title : '';
  const category = upload.category || '';
  return quality({
    duration: upload.duration,
    partCount: Number.isSafeInteger(upload.parts) && upload.parts > 0 ? upload.parts : 1,
    views: Number.isFinite(upload.views) && upload.views >= 0 ? upload.views : 0,
    followers: ctx?.followersByMid.get(row.mid) ?? 0,
    title,
    category,
    mid: Number(row.mid),
    topicWeight,
    creatorWeight,
    celebrityFactor: celebrityFactor({mid: Number(row.mid), category}),
    collectionFactor: collectionFactor({title}),
    varietyFactor: varietyFactor({title, category, staff: upload.staff})
  });
}

// Never infer all-upload duration or quality from selected works or a partial page.
function withDurations(board, batches) {
  const stats = new Map();
  for (const batch of batches) {
    if (batch.start !== board.start || batch.end !== board.end) throw new Error('统计窗口不一致');
    for (const [mid, stat] of Object.entries(batch.results)) stats.set(mid, stat);
  }
  const ctx = board._context;
  const rows = [], pending = [];
  for (const row of board.rows) {
    const stat = stats.get(row.mid);
    if (!stat || !Number.isSafeInteger(stat.uploads) || stat.uploads < row.count ||
        !Number.isSafeInteger(stat.seconds) || stat.seconds <= 0) {
      pending.push({mid: row.mid, author: row.author});
      continue;
    }
    let allMean = null;
    if (Array.isArray(stat.videos) && stat.videos.length === stat.uploads &&
        stat.videos.every(u => Number.isSafeInteger(u.duration) && u.duration > 0)) {
      const totalQuality = stat.videos.reduce((sum, u) => sum + uploadQuality(u, row, ctx), 0);
      allMean = totalQuality / stat.uploads;
    } else if (Number.isFinite(stat.allMean) && stat.allMean > 0) {
      allMean = stat.allMean;
    } else {
      pending.push({mid: row.mid, author: row.author});
      continue;
    }
    const {videos: _ignored, ...summary} = stat;
    const averageSeconds = stat.seconds / stat.uploads;
    const lengthFactor = durationFactor(averageSeconds);
    rows.push({...row, ...summary, mean: allMean, allMean, averageSeconds, lengthFactor, score: allMean * row.factor * lengthFactor});
  }
  rows.sort((a,b) => b.score - a.score || b.mean - a.mean || Number(a.mid) - Number(b.mid));
  rows.forEach((row,i) => { row.rank = i + 1; });
  return {...board, rows, pending};
}

if (typeof module !== 'undefined') {
  module.exports = {dailyRanking, quality, timeFactor, recommendScore, eligibleVideos, quantityFactor, durationFactor, withDurations, celebrityFactor, varietyFactor};
  if (require.main === module) {
    const fs = require('node:fs');
    let ranking = dailyRanking(JSON.parse(fs.readFileSync('_site/data/videos.json', 'utf8')));
    const inputs = process.argv.slice(2);
    if (inputs[0] !== '--candidates') {
      const batches = inputs.map(file => JSON.parse(fs.readFileSync(file, 'utf8')));
      const previous = JSON.parse(fs.readFileSync('data/creators.json', 'utf8'));
      if (previous.end === ranking.end && previous.formulaVersion === FORMULA_VERSION) {
        const results = {};
        for (const {mid, uploads, seconds, shorts, unavailable = 0, allMean} of previous.rows) {
          if (uploads && Number.isFinite(allMean) && allMean > 0) {
            results[mid] = {uploads, seconds, shorts, unavailable, allMean};
          }
        }
        batches.unshift({start: previous.start, end: previous.end, results});
      }
      ranking = withDurations(ranking, batches);
      console.log('待核实', ranking.pending.map(r => r.author));
      if (!ranking.rows.length) throw new Error('未能取得全年时长，保留上期榜单');
    }
    fs.writeFileSync('_site/data/creators.json', JSON.stringify(ranking));
    console.log('入榜 UP 主', ranking.rows.length);
  }
}
