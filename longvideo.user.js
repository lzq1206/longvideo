// ==UserScript==
// @name         B站长片放映室
// @namespace    https://lzq1206.github.io/longvideo/
// @version      1.0.0
// @description  在 B 站当前页面筛选长视频并按综合评分排列
// @match        https://www.bilibili.com/*
// @match        https://search.bilibili.com/*
// @match        https://space.bilibili.com/*
// @grant        GM_xmlhttpRequest
// @connect      api.bilibili.com
// @run-at       document-idle
// ==/UserScript==

(() => {
  'use strict';
  const MIN_DURATION = 1200, MIN_VIEWS = 500000;
  // A = 时长系数 × 播放系数 × 粉丝系数 × 新鲜度。
  const score = (duration, views, followers, published, now = Date.now() / 1000) => {
    const days = Math.max(0, (now - published) / 86400);
    return (duration / 1200) * (1 + Math.log1p(views / 500000)) *
      (1 + Math.log1p(followers / 100000)) * (0.1 + 0.9 / (1 + days / 30));
  };
  const selectors = '.bili-video-card, .video-card, .video-page-card-small, .small-item, .video-item';
  const cache = new Map(), fansCache = new Map(), pending = new Set();
  const originals = new Map();
  let active = true, working = false, scanTimer, renderTimer;
  const api = path => new Promise((resolve, reject) => {
    GM_xmlhttpRequest({
      method: 'GET', url: 'https://api.bilibili.com' + path, timeout: 15000,
      onload: response => {
        try {
          const json = JSON.parse(response.responseText);
          if (response.status !== 200 || json.code !== 0) throw new Error(json.message || '请求失败');
          resolve(json.data);
        } catch (error) { reject(error); }
      },
      onerror: () => reject(new Error('网络错误')),
      ontimeout: () => reject(new Error('请求超时'))
    });
  });
  const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));
  async function load(id) {
    const v = await api('/x/web-interface/view?bvid=' + encodeURIComponent(id));
    if (!Number.isFinite(v.duration) || !Number.isFinite(v.stat?.view) || !v.owner?.mid || !v.pubdate) throw new Error('视频信息不完整');
    const base = { id, duration: v.duration, views: v.stat.view, published: v.pubdate, title: v.title, author: v.owner.name, mid: v.owner.mid };
    if (base.duration < MIN_DURATION || base.views < MIN_VIEWS) return { ...base, eligible: false };
    let followers = fansCache.get(base.mid);
    if (followers === undefined) {
      const stats = await api('/x/relation/stat?vmid=' + encodeURIComponent(base.mid));
      if (!Number.isFinite(stats.follower)) throw new Error('粉丝数不可用');
      followers = stats.follower;
      fansCache.set(base.mid, followers);
      await sleep(250);
    }
    return { ...base, followers, eligible: true };
  }

  const panel = document.createElement('aside');
  panel.id = 'longvideo-panel';
  panel.innerHTML = '<div class="lv-head"><div><b>▶ 长片放映室</b><small>当前页面 · 长视频筛选</small></div><button class="lv-toggle" type="button">暂停筛选</button></div><div class="lv-body"><p class="lv-explain">≥20分钟 · ≥50万播放<br>按时长、播放、粉丝与新鲜度综合排序</p><p class="lv-state" role="status">正在识别页面视频…</p><ol class="lv-list"></ol><button class="lv-retry" type="button" hidden>重试失败项目</button><p class="lv-note">仅处理当前页面出现的视频；排序显示在此面板。数据读取失败时不显示该视频。</p></div>';
  document.body.append(panel);
  const style = document.createElement('style');
  style.textContent = '#longvideo-panel{position:fixed;right:16px;bottom:16px;width:300px;max-height:65vh;z-index:2147483646;background:#f7f8f2;color:#263b30;border:1px solid #cad8c8;box-shadow:0 8px 32px #0003;border-radius:12px;font:13px/1.5 Arial,sans-serif;overflow:hidden}#longvideo-panel *{box-sizing:border-box}#longvideo-panel .lv-head{background:#244e3c;color:#f5f8e8;padding:12px;display:flex;align-items:center;justify-content:space-between;gap:8px}#longvideo-panel .lv-head small{display:block;color:#c5d8c5;font-size:10px}#longvideo-panel button{cursor:pointer}#longvideo-panel .lv-toggle{border:1px solid #a8c1a5;color:#fff;background:transparent;border-radius:5px;padding:5px 7px;white-space:nowrap}#longvideo-panel .lv-body{max-height:calc(65vh - 60px);overflow:auto;padding:0 12px 12px}#longvideo-panel p{margin:10px 0;color:#758477;font-size:11px}#longvideo-panel .lv-state{color:#315842}#longvideo-panel ol{padding-left:22px;margin:0}#longvideo-panel li{padding:7px 0;border-top:1px solid #e0e8de}#longvideo-panel a{color:#243e30;text-decoration:none;font-weight:bold;display:block}#longvideo-panel li small{display:block;color:#87948a;font-size:10px}#longvideo-panel .lv-retry{border:1px solid #b4c8b1;background:#fff;border-radius:5px;padding:5px;color:#315842}@media(max-width:600px){#longvideo-panel{width:240px;max-height:45vh;right:8px;bottom:8px}#longvideo-panel .lv-body{max-height:calc(45vh - 60px)}}';
  document.head.append(style);
  const list = panel.querySelector('.lv-list'), state = panel.querySelector('.lv-state'), toggle = panel.querySelector('.lv-toggle'), retry = panel.querySelector('.lv-retry');
  function setHidden(card, hide) {
    if (hide) { if (!originals.has(card)) originals.set(card, card.style.display); card.style.display = 'none'; }
    else if (originals.has(card)) { card.style.display = originals.get(card); originals.delete(card); }
  }
  function cards() {
    return [...document.querySelectorAll(selectors)].filter(el => !el.parentElement?.closest(selectors));
  }
  function idFor(card) {
    const link = card.querySelector('a[href*="/video/BV"]');
    return link?.href.match(/\/video\/(BV[0-9A-Za-z]+)/)?.[1] || null;
  }
  function scan() {
    if (!active) return;
    const seen = new Set();
    for (const card of cards()) {
      const id = idFor(card); if (!id) continue;
      seen.add(id);
      const entry = cache.get(id);
      setHidden(card, !entry || entry.error || !entry.eligible);
      if (!entry && !pending.has(id)) pending.add(id);
    }
    for (const card of originals.keys()) if (!card.isConnected) originals.delete(card);
    render(seen); processQueue();
  }
  function render(seen = new Set(cards().map(idFor).filter(Boolean))) {
    const entries = [...seen].map(id => cache.get(id)).filter(v => v?.eligible);
    entries.sort((a, b) => score(b.duration,b.views,b.followers,b.published) - score(a.duration,a.views,a.followers,a.published));
    const errors = [...seen].filter(id => cache.get(id)?.error).length;
    list.replaceChildren();
    for (const v of entries) {
      const li = document.createElement('li'), a = document.createElement('a'), meta = document.createElement('small');
      a.href = 'https://www.bilibili.com/video/' + v.id; a.target = '_blank'; a.rel = 'noopener noreferrer'; a.textContent = v.title;
      meta.textContent = v.author + ' · ' + (v.views / 10000).toFixed(1) + '万播放 · ' + Math.floor(v.duration / 60) + '分钟 · A ' + score(v.duration,v.views,v.followers,v.published).toFixed(2);
      li.append(a, meta); list.append(li);
    }
    state.textContent = active ? '符合条件 ' + entries.length + ' · 待处理 ' + pending.size + ' · 失败 ' + errors : '筛选已暂停';
    retry.hidden = !active || !errors;
  }
  async function processQueue() {
    if (working || !active) return;
    working = true;
    while (active && pending.size) {
      const id = pending.values().next().value;
      try { cache.set(id, await load(id)); } catch (_) { cache.set(id, {error:true}); }
      pending.delete(id);
      scan();
      await sleep(450);
    }
    working = false;
  }
  toggle.addEventListener('click', () => {
    active = !active; toggle.textContent = active ? '暂停筛选' : '开启筛选';
    if (!active) { for (const card of [...originals.keys()]) setHidden(card, false); pending.clear(); }
    else scan();
    render();
  });
  retry.addEventListener('click', () => { for (const [id, v] of cache) if (v.error) cache.delete(id); scan(); });
  const observer = new MutationObserver(records => {
    if (records.every(r => panel.contains(r.target))) return;
    clearTimeout(scanTimer); scanTimer = setTimeout(scan, 500);
  });
  observer.observe(document.body, {childList:true, subtree:true});
  scan();
})();
