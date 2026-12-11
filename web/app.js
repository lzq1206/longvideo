'use strict';
// 配置已部署的 Worker URL，例如 https://longvideo.example.workers.dev
const API_BASE = '';
const grid = document.querySelector('#grid'), state = document.querySelector('#status'), count = document.querySelector('#count'), updated = document.querySelector('#updated'), more = document.querySelector('#more');
let videos = [], seen = new Set(), fans = new Map(), page = 0, sort = 'score', query = '', busy = false, failed = [];
const fmt = n => n >= 10000 ? (n / 10000).toFixed(1).replace(/\.0$/, '') + '万' : String(n);
const dur = n => [Math.floor(n / 3600), Math.floor(n % 3600 / 60), n % 60].map((x,i) => i ? String(x).padStart(2,'0') : x).filter((_,i) => i || n >= 3600).join(':');
const score = v => (v.duration / 1200) * (1 + Math.log1p(v.views / 500000)) * (1 + Math.log1p(v.followers / 100000)) * (0.1 + 0.9 / (1 + Math.max(0,(Date.now()/1000-v.published)/86400)/30));
const delay = ms => new Promise(r => setTimeout(r,ms));
async function request(path) {
  const response = await fetch(API_BASE + path);
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || '接口请求失败');
  return data;
}
function render() {
  const filtered = videos.filter(v => (v.title + ' ' + v.author).toLowerCase().includes(query)).sort((a,b) => sort === 'score' ? score(b)-score(a) : b[sort]-a[sort]);
  count.textContent = '找到 ' + filtered.length + ' 部长视频 · 已加载 ' + page + ' 页';
  grid.replaceChildren();
  for (const v of filtered) {
    const a = document.createElement('a'); a.className = 'card'; a.href = 'https://www.bilibili.com/video/' + encodeURIComponent(v.id); a.target = '_blank'; a.rel = 'noopener noreferrer';
    const cover = document.createElement('div'); cover.className = 'cover'; const img = document.createElement('img'); img.loading = 'lazy'; img.referrerPolicy = 'no-referrer'; img.alt = '';
    try { const u = new URL(v.cover); if (u.protocol === 'https:' && (u.hostname === 'hdslb.com' || u.hostname.endsWith('.hdslb.com'))) img.src = u.href; } catch (_) {}
    const time = document.createElement('span'); time.className='duration'; time.textContent=dur(v.duration); cover.append(img,time);
    const title=document.createElement('h3'); title.textContent=v.title;
    const details=document.createElement('div'); details.className='details'; const author=document.createElement('span'); author.textContent='UP  '+v.author; const stats=document.createElement('span'); stats.textContent='▷ '+fmt(v.views)+' · '+new Date(v.published*1000).toLocaleDateString('zh-CN'); details.append(author,stats);
    const badge=document.createElement('span'); badge.className='score'; badge.textContent='推荐 A '+score(v).toFixed(2)+' · 粉丝 '+fmt(v.followers); a.append(cover,title,details,badge); grid.append(a);
  }
  more.hidden = !API_BASE || page >= 10;
  more.disabled = busy;
}
async function load() {
  if (busy) return;
  if (!API_BASE) { count.textContent='尚未连接数据服务'; state.textContent='数据服务尚未配置，暂时无法显示视频。'; return; }
  busy=true; more.disabled=true; state.textContent='正在从 B 站获取热门视频…';
  try {
    const data = await request('?kind=popular&page='+(page+1));
    if (!Array.isArray(data.items)) throw new Error('数据格式异常');
    page++;
    const candidates=data.items.filter(v => v.duration>=1200 && v.views>=500000 && v.published>0 && !seen.has(v.id));
    for (const v of candidates) {
      seen.add(v.id);
      try {
        if (!fans.has(v.mid)) { const f=await request('?kind=followers&mid='+encodeURIComponent(v.mid)); if (!Number.isFinite(f.followers) || f.followers<0) throw new Error('粉丝数不可用'); fans.set(v.mid,f.followers); await delay(200); }
        videos.push({...v,followers:fans.get(v.mid)});
      } catch (_) { failed.push(v); }
      render();
    }
    state.textContent = failed.length ? failed.length+' 条视频未能获取粉丝数，因此未计分。' : (videos.length ? '' : '本次没有符合条件的视频，可以继续获取下一页。');
    updated.textContent = '本次读取于 '+new Date().toLocaleTimeString('zh-CN');
  } catch (err) { state.textContent = '数据获取失败：'+err.message+'。请稍后重试。'; }
  finally { busy=false; render(); }
}
document.querySelectorAll('.tabs button').forEach(button=>button.addEventListener('click',()=>{document.querySelector('.tabs .active').classList.remove('active');button.classList.add('active');sort=button.dataset.sort;render();}));
document.querySelector('#search').addEventListener('input',e=>{query=e.target.value.trim().toLowerCase();render();});
more.addEventListener('click',load);
render();load();
