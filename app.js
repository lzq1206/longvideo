const grid = document.querySelector('#grid'), statusEl = document.querySelector('#status'), count = document.querySelector('#count'), updated = document.querySelector('#updated'), more = document.querySelector('#more');
let videos = [], sort = 'score', visible = 12, query = '';
const number = n => n >= 10000 ? (n / 10000).toFixed(1).replace(/\.0$/, '') + '万' : String(n);
const duration = n => [Math.floor(n / 3600), Math.floor(n % 3600 / 60), n % 60].map((x, i) => i ? String(x).padStart(2, '0') : x).filter((_, i) => i || n >= 3600).join(':');
const score = v => v.views / Math.pow(Math.max(0, (Date.now() / 1000 - v.published) / 86400) + 2, 0.8);
function render() {
  const filtered = videos.filter(v => (v.title + ' ' + v.author).toLowerCase().includes(query)).sort((a, b) => sort === 'score' ? score(b) - score(a) : b[sort] - a[sort]);
  count.textContent = '找到 ' + filtered.length + ' 部长视频';
  grid.replaceChildren();
  for (const v of filtered.slice(0, visible)) {
    const a = document.createElement('a'); a.className = 'card'; a.href = 'https://www.bilibili.com/video/' + encodeURIComponent(v.bvid) + '/'; a.target = '_blank'; a.rel = 'noopener noreferrer';
    const cover = document.createElement('div'); cover.className = 'cover';
    const img = document.createElement('img'); img.loading = 'lazy'; img.referrerPolicy = 'no-referrer'; img.alt = ''; if (/^https?:\/\//.test(v.cover)) img.src = v.cover.replace(/^http:/, 'https:');
    const time = document.createElement('span'); time.className = 'duration'; time.textContent = duration(v.duration); cover.append(img, time);
    const title = document.createElement('h3'); title.textContent = v.title;
    const details = document.createElement('div'); details.className = 'details'; const author = document.createElement('span'); author.textContent = 'UP  ' + v.author; const stats = document.createElement('span'); stats.textContent = '▷ ' + number(v.views) + '  ·  ' + new Date(v.published * 1000).toLocaleDateString('zh-CN'); details.append(author, stats);
    const badge = document.createElement('span'); badge.className = 'score'; badge.textContent = '近期热度 ' + number(Math.round(score(v))); a.append(cover, title, details, badge); grid.append(a);
  }
  statusEl.textContent = filtered.length ? '' : (videos.length ? '没有找到匹配的视频，换个关键词试试。' : '暂无符合条件的视频。首次采集完成后，片单会自动出现在这里。');
  more.hidden = visible >= filtered.length;
}
document.querySelectorAll('.tabs button').forEach(button => button.addEventListener('click', () => { document.querySelector('.tabs .active').classList.remove('active'); button.classList.add('active'); sort = button.dataset.sort; visible = 12; render(); }));
document.querySelector('#search').addEventListener('input', e => {query = e.target.value.trim().toLowerCase(); visible = 12; render();});
more.addEventListener('click', () => {visible += 12; render();});
fetch('data/videos.json', {cache:'no-cache'}).then(r => {if (!r.ok) throw Error('数据请求失败'); return r.json();}).then(data => {videos = (Array.isArray(data.videos) ? data.videos : []).filter(v => v.duration >= 1200 && v.views >= 500000 && /^BV[a-zA-Z0-9]+$/.test(v.bvid) && Number.isFinite(v.published) && v.published > 0); updated.textContent = data.updated ? '数据更新于 ' + new Date(data.updated * 1000).toLocaleString('zh-CN') : '等待首次采集'; render();}).catch(() => {count.textContent = '数据暂不可用'; statusEl.textContent = '加载失败，请稍后刷新页面重试。';});
