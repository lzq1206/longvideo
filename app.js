'use strict';
const DATA_URL = 'https://raw.githubusercontent.com/lzq1206/longvideo/main/data/videos.json';
const excludedCategories = new Set(["MV", "VOCALOID·UTAU", "乐评盘点", "原创音乐", "教育", "校园学习", "游戏攻略", "演奏", "电音", "翻唱", "职业职场", "说唱", "课程教育", "音乐", "音乐教学", "音乐现场", "音乐综合"]);
const excludedTitle = new RegExp("四六级|考研政治|考研英语|考研数学|肖[四八].{0,12}(?:讲解|带背|分析题|精讲)|(?:高考|中考|雅思|托福|公务员|事业编|法考|教资).{0,12}(?:备考|课程|真题|刷题|考点|词汇)|公开课|网课|自习室|陪你学习|study\\s*with\\s*me|(?:全套|零基础|从零开始).{0,12}(?:课程|教学|教程)|歌单|纯音乐|背景音乐|助眠音乐|音乐合辑|音乐制作人.{0,20}回顾|歌剧老师.{0,12}锐评|(?:演唱会|音乐节|音乐会).{0,12}(?:全场|完整版|实录)|(?:首首动听|无损音乐)|游戏攻略|通关攻略|通关流程|全结局全剧情流程|(?:通关|收集|玩法|关卡|养成|配队|新手|开荒|保姆级).{0,8}(?:攻略|指南|教学)|(?:攻略|指南).{0,8}(?:配队|开荒|通关|养成)|全(?:流程|收集|成就|结局).{0,10}(?:攻略|教程)|阵容搭配|技能加点", 'i');
const grid = document.querySelector('#grid'), state = document.querySelector('#status'), count = document.querySelector('#count'), updated = document.querySelector('#updated'), more = document.querySelector('#more');
let videos = [], sort = 'score', query = '', visible = 12;
const fmt = n => n >= 10000 ? (n / 10000).toFixed(1).replace(/\.0$/, '') + '万' : String(n);
const dur = n => [Math.floor(n / 3600), Math.floor(n % 3600 / 60), n % 60].map((x,i) => i ? String(x).padStart(2,'0') : x).filter((_,i) => i || n >= 3600).join(':');
const score = v => (v.duration / 1200) * (1 + Math.log1p(v.views / 500000)) * (1 + Math.log1p(v.followers / 100000)) * (0.1 + 0.9 / (1 + Math.max(0,(Date.now()/1000-v.published)/86400)/30));
const range = document.querySelector('#date-range');
const from = document.querySelector('#date-from');
const to = document.querySelector('#date-to');
const customDates = document.querySelector('#custom-dates');
const day = 86400;
const chinaDayStart = value => Date.parse(value + 'T00:00:00+08:00') / 1000;

function publicationBounds() {
  if (range.value === 'all') return [-Infinity, Infinity];
  if (range.value === 'custom') {
    return [from.value ? chinaDayStart(from.value) : -Infinity,
            to.value ? chinaDayStart(to.value) + day : Infinity];
  }
  return [Date.now() / 1000 - Number(range.value) * day, Infinity];
}

function render() {
  const [start, end] = publicationBounds();
  if (start >= end) {
    grid.replaceChildren();
    count.textContent = '找到 0 部长视频';
    state.textContent = '开始日期必须早于或等于结束日期。';
    more.hidden = true;
    return;
  }
  const filtered = videos.filter(v => v.published >= start && v.published < end && (v.title + ' ' + v.author).toLowerCase().includes(query)).sort((a,b) => sort === 'score' ? score(b)-score(a) : b[sort]-a[sort]);
  count.textContent = '找到 ' + filtered.length + ' 部长视频';
  grid.replaceChildren();
  for (const v of filtered.slice(0,visible)) {
    const a = document.createElement('a'); a.className='card'; a.href='https://www.bilibili.com/video/'+encodeURIComponent(v.bvid); a.target='_blank'; a.rel='noopener noreferrer';
    const cover=document.createElement('div'); cover.className='cover'; const img=document.createElement('img'); img.loading='lazy'; img.referrerPolicy='no-referrer'; img.alt='';
    try {const u=new URL(v.cover.replace(/^http:/,'https:')); if(u.protocol==='https:' && (u.hostname==='hdslb.com'||u.hostname.endsWith('.hdslb.com'))) img.src=u.href;} catch (_) {}
    const time=document.createElement('span'); time.className='duration'; time.textContent=dur(v.duration); cover.append(img,time);
    const title=document.createElement('h3'); title.textContent=v.title;
    const details=document.createElement('div'); details.className='details'; const author=document.createElement('span'); author.textContent='UP  '+v.author; const stats=document.createElement('span'); stats.textContent='▷ '+fmt(v.views)+' · '+new Date(v.published*1000).toLocaleDateString('zh-CN'); details.append(author,stats);
    const badge=document.createElement('span'); badge.className='score'; badge.textContent='推荐 A '+score(v).toFixed(2)+' · 粉丝 '+fmt(v.followers); a.append(cover,title,details,badge); grid.append(a);
  }
  state.textContent=filtered.length?'':(videos.length?'当前时间范围和关键词下没有符合条件的视频。':'暂无符合条件的视频，请等待采集完成。');
  more.hidden=visible>=filtered.length;
}
document.querySelectorAll('.tabs button').forEach(button=>button.addEventListener('click',()=>{document.querySelector('.tabs .active').classList.remove('active');button.classList.add('active');sort=button.dataset.sort;visible=12;render();}));
document.querySelector('#search').addEventListener('input',e=>{query=e.target.value.trim().toLowerCase();visible=12;render();});
for (const field of [range, from, to]) {
  field.addEventListener('change', () => {
    customDates.hidden = range.value !== 'custom';
    visible = 12;
    render();
  });
}
more.addEventListener('click',()=>{visible+=12;render();});
fetch(DATA_URL,{cache:'no-cache'}).then(r=>{if(!r.ok)throw Error('数据请求失败');return r.json();}).then(data=>{
 videos=(Array.isArray(data.videos)?data.videos:[]).filter(v=>!excludedCategories.has(v.category)&&!excludedTitle.test(v.title)&&v.duration>=1200&&v.views>=500000&&Number.isFinite(v.followers)&&v.followers>=0&&Number.isFinite(v.published)&&v.published>0&&/^BV[0-9A-Za-z]+$/.test(v.bvid)&&typeof v.title==='string'&&typeof v.author==='string');
 updated.textContent=data.updated?'数据更新于 '+new Date(data.updated*1000).toLocaleString('zh-CN'):'等待首次采集';render();
}).catch(()=>{count.textContent='数据暂不可用';state.textContent='加载失败，请稍后刷新页面重试。';});
