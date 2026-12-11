'use strict';
const DATA_URL = 'https://raw.githubusercontent.com/lzq1206/longvideo/main/data/videos.json';
const grid = document.querySelector('#grid'), state = document.querySelector('#status'), count = document.querySelector('#count'), updated = document.querySelector('#updated'), more = document.querySelector('#more');
let videos = [], sort = 'score', query = '', visible = 12;
const fmt = n => n >= 10000 ? (n / 10000).toFixed(1).replace(/\.0$/, '') + '万' : String(n);
const dur = n => [Math.floor(n / 3600), Math.floor(n % 3600 / 60), n % 60].map((x,i) => i ? String(x).padStart(2,'0') : x).filter((_,i) => i || n >= 3600).join(':');
const score = v => (v.duration / 1200) * (1 + Math.log1p(v.views / 500000)) * (1 + Math.log1p(v.followers / 100000)) * (0.1 + 0.9 / (1 + Math.max(0,(Date.now()/1000-v.published)/86400)/30));
function render() {
  const filtered = videos.filter(v => (v.title + ' ' + v.author).toLowerCase().includes(query)).sort((a,b) => sort === 'score' ? score(b)-score(a) : b[sort]-a[sort]);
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
  state.textContent=filtered.length?'':(videos.length?'没有找到匹配的视频，换个关键词试试。':'暂无符合条件的视频，请等待采集完成。');
  more.hidden=visible>=filtered.length;
}
document.querySelectorAll('.tabs button').forEach(button=>button.addEventListener('click',()=>{document.querySelector('.tabs .active').classList.remove('active');button.classList.add('active');sort=button.dataset.sort;visible=12;render();}));
document.querySelector('#search').addEventListener('input',e=>{query=e.target.value.trim().toLowerCase();visible=12;render();});
more.addEventListener('click',()=>{visible+=12;render();});
fetch(DATA_URL,{cache:'no-cache'}).then(r=>{if(!r.ok)throw Error('数据请求失败');return r.json();}).then(data=>{
 videos=(Array.isArray(data.videos)?data.videos:[]).filter(v=>v.duration>=1200&&v.views>=500000&&Number.isFinite(v.followers)&&v.followers>=0&&Number.isFinite(v.published)&&v.published>0&&/^BV[0-9A-Za-z]+$/.test(v.bvid)&&typeof v.title==='string'&&typeof v.author==='string');
 updated.textContent=data.updated?'数据更新于 '+new Date(data.updated*1000).toLocaleString('zh-CN'):'等待首次采集';render();
}).catch(()=>{count.textContent='数据暂不可用';state.textContent='加载失败，请稍后刷新页面重试。';});
