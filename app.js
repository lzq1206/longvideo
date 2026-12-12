'use strict';

const DATA_URL = './data/videos.json';

const excludedCategories = new Set([
  'AI音乐', '音乐粉丝饭拍', '电台', 'MV', 'VOCALOID·UTAU', '乐评盘点', '原创音乐', '教育', '校园学习', '游戏攻略',
  '演奏', '电音', '翻唱', '职业职场', '说唱', '课程教育', '音乐', '音乐教学',
  '音乐现场', '音乐综合'
]);

const excludedTitle = new RegExp(
  '四六级|考研政治|考研英语|考研数学|肖[四八].{0,12}(?:讲解|带背|分析题|精讲)|' +
  '(?:高考|中考|雅思|托福|公务员|事业编|法考|教资).{0,12}(?:备考|课程|真题|刷题|考点|词汇)|' +
  '公开课|网课|自习室|陪你学习|study\\s*with\\s*me|(?:全套|零基础|从零开始).{0,12}(?:课程|教学|教程)|' +
  '歌单|纯音乐|背景音乐|助眠音乐|音乐合辑|音乐制作人.{0,20}回顾|歌剧老师.{0,12}锐评|' +
  '(?:演唱会|音乐节|音乐会).{0,12}(?:全场|完整版|实录)|(?:首首动听|无损音乐)|' +
  '游戏攻略|通关攻略|通关流程|全结局全剧情流程|(?:通关|收集|玩法|关卡|养成|配队|新手|开荒|保姆级).{0,8}(?:攻略|指南|教学)|' +
  '(?:攻略|指南).{0,8}(?:配队|开荒|通关|养成)|全(?:流程|收集|成就|结局).{0,10}(?:攻略|教程)|阵容搭配|技能加点',
  'i'
);

const els = {
  grid: document.querySelector('#grid'),
  status: document.querySelector('#status'),
  count: document.querySelector('#count'),
  countPill: document.querySelector('#count-pill'),
  updated: document.querySelector('#updated'),
  scrollSentinel: document.querySelector('#scroll-sentinel'),
  streamMsg: document.querySelector('#stream-msg'),
  backTop: document.querySelector('#back-top'),
  search: document.querySelector('#search'),
  searchClear: document.querySelector('#search-clear'),
  sortTabs: document.querySelector('#sort-tabs'),
  tabIndicator: document.querySelector('#tab-indicator'),
  dateRange: document.querySelector('#date-range'),
  dateFrom: document.querySelector('#date-from'),
  dateTo: document.querySelector('#date-to'),
  customDates: document.querySelector('#custom-dates'),
  dateReset: document.querySelector('#date-reset'),
  catBar: document.querySelector('#cat-bar'),
  clearFilters: document.querySelector('#clear-filters'),
  viewToggle: document.querySelector('#view-toggle'),
  themeToggle: document.querySelector('#theme-toggle'),
  brandReset: document.querySelector('#brand-reset'),
  aboutOpen: document.querySelector('#about-open'),
  footerAbout: document.querySelector('#footer-about'),
  drawer: document.querySelector('#method-drawer'),
  drawerBackdrop: document.querySelector('#drawer-backdrop'),
  drawerClose: document.querySelector('#drawer-close'),
  scrollProgress: document.querySelector('#scroll-progress'),
  toast: document.querySelector('#toast')
};

const STORAGE_KEYS = {
  saved: 'longvideo_saved_bvids_v1',
  theme: 'longvideo_theme_v1',
  view: 'longvideo_view_v1',
  cache: 'longvideo_data_cache_v1'
};

const BATCH_SIZE = 12;
const DAY_SEC = 86400;

let videos = [];
let currentFiltered = [];
let renderedCount = 0;
let sort = 'score';
let activeCategory = 'all';
let query = '';
let viewMode = 'grid';
let savedBvids = new Set();
let toastTimer = null;
let cardObserver = null;
let sentinelObserver = null;

function readStorage(key, fallback) {
  try {
    const val = localStorage.getItem(key);
    return val !== null ? val : fallback;
  } catch (_) {
    return fallback;
  }
}

function writeStorage(key, val) {
  try {
    localStorage.setItem(key, val);
  } catch (_) {}
}

function loadPreferences() {
  try {
    const raw = readStorage(STORAGE_KEYS.saved, '[]');
    const parsed = JSON.parse(raw);
    if (Array.isArray(parsed)) savedBvids = new Set(parsed);
  } catch (_) {
    savedBvids = new Set();
  }

  const savedTheme = readStorage(STORAGE_KEYS.theme, 'paper');
  applyTheme(savedTheme === 'darkroom' ? 'darkroom' : 'paper', false);

  const savedView = readStorage(STORAGE_KEYS.view, 'grid');
  applyViewMode(savedView === 'list' ? 'list' : 'grid', false);
}

function applyTheme(theme, persist = true) {
  document.documentElement.setAttribute('data-theme', theme);
  els.themeToggle.setAttribute('aria-pressed', String(theme === 'darkroom'));
  const metaTheme = document.querySelector('meta[name="theme-color"]');
  if (metaTheme) metaTheme.setAttribute('content', theme === 'darkroom' ? '#0D0D0C' : '#F4F1EA');
  if (persist) writeStorage(STORAGE_KEYS.theme, theme);
}

function applyViewMode(mode, persist = true) {
  viewMode = mode;
  els.grid.classList.toggle('list-mode', mode === 'list');
  els.viewToggle.setAttribute('aria-pressed', String(mode === 'list'));
  if (persist) writeStorage(STORAGE_KEYS.view, mode);
}

function showToast(msg) {
  els.toast.textContent = msg;
  els.toast.classList.add('show');
  if (toastTimer) clearTimeout(toastTimer);
  toastTimer = setTimeout(() => els.toast.classList.remove('show'), 1900);
}

const fmt = n => (n >= 10000 ? (n / 10000).toFixed(1).replace(/\.0$/, '') + '万' : String(n));

const dur = n =>
  [Math.floor(n / 3600), Math.floor((n % 3600) / 60), n % 60]
    .map((x, i) => (i ? String(x).padStart(2, '0') : x))
    .filter((_, i) => i || n >= 3600)
    .join(':');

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
    v.topicWeight = rarityWeight(topics.get(key), 2.5, 12) * (gameCategory.test(key) ? 0.12 : 1);
    v.creatorCount = creators.get(creatorKey(v));
    v.creatorWeight = rarityWeight(v.creatorCount, 1.5, 4);
    v.partCount = Number.isSafeInteger(v.parts) && v.parts > 0 ? v.parts : null;
  }
}

const score = v =>
  (v.duration / (v.partCount || 1) / 1200) * v.topicWeight * v.creatorWeight *
  (1 + Math.log1p(v.views / 500000)) *
  (1 + Math.log1p(v.followers / 100000)) *
  (0.1 + 0.9 / (1 + Math.max(0, (Date.now() / 1000 - v.published) / DAY_SEC) / 30));

const chinaDayStart = value => Date.parse(value + 'T00:00:00+08:00') / 1000;

function formatDate(ts) {
  const d = new Date(ts * 1000);
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, '0');
  const day = String(d.getDate()).padStart(2, '0');
  return `${y}.${m}.${day}`;
}

function sanitizeCover(url) {
  try {
    const u = new URL(String(url || '').replace(/^http:/, 'https:'));
    if (u.protocol === 'https:' && (u.hostname === 'hdslb.com' || u.hostname.endsWith('.hdslb.com'))) {
      return u.href;
    }
  } catch (_) {}
  return '';
}

function publicationBounds() {
  if (els.dateRange.value === 'all') return [-Infinity, Infinity];
  if (els.dateRange.value === 'custom') {
    return [
      els.dateFrom.value ? chinaDayStart(els.dateFrom.value) : -Infinity,
      els.dateTo.value ? chinaDayStart(els.dateTo.value) + DAY_SEC : Infinity
    ];
  }
  return [Date.now() / 1000 - Number(els.dateRange.value) * DAY_SEC, Infinity];
}

function updateTabIndicator() {
  const activeBtn = els.sortTabs.querySelector('button.active');
  if (!activeBtn || !els.tabIndicator) return;
  els.tabIndicator.style.width = activeBtn.offsetWidth + 'px';
  els.tabIndicator.style.transform = `translate3d(${activeBtn.offsetLeft}px, 0, 0)`;
}

function bookmarkSvg(isSaved) {
  return `<svg viewBox="0 0 16 16" width="14" height="14" fill="${isSaved ? 'currentColor' : 'none'}" aria-hidden="true">
    <path d="M3.5 2.5h9v11.2L8 10.6l-4.5 3.1V2.5Z" stroke="currentColor" stroke-width="1.35" stroke-linejoin="round"/>
  </svg>`;
}

function toggleSave(bvid) {
  if (savedBvids.has(bvid)) {
    savedBvids.delete(bvid);
    showToast('已移出收藏片单');
  } else {
    savedBvids.add(bvid);
    showToast('已加入收藏片单');
  }
  writeStorage(STORAGE_KEYS.saved, JSON.stringify([...savedBvids]));
  renderCategories();
  if (activeCategory === '__saved__') {
    render();
  } else {
    const isSaved = savedBvids.has(bvid);
    document.querySelectorAll(`.save-btn[data-bvid="${bvid}"]`).forEach(btn => {
      btn.classList.toggle('saved', isSaved);
      btn.title = isSaved ? '取消收藏' : '收藏片单';
      btn.setAttribute('aria-label', isSaved ? '取消收藏' : '收藏片单');
      btn.innerHTML = bookmarkSvg(isSaved);
    });
  }
}

function renderCategories() {
  const counts = new Map();
  for (const v of videos) {
    const cat = v.category || '其他';
    counts.set(cat, (counts.get(cat) || 0) + 1);
  }
  const sortedCats = [...counts.entries()].sort((a, b) => b[1] - a[1]);

  els.catBar.replaceChildren();

  const addPill = (key, label, num, extraClass = '') => {
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'cat-pill' + (extraClass ? ' ' + extraClass : '') + (activeCategory === key ? ' active' : '');
    btn.dataset.cat = key;
    const text = document.createElement('span');
    text.textContent = label;
    const countSpan = document.createElement('span');
    countSpan.className = 'cat-num';
    countSpan.textContent = String(num);
    btn.append(text, countSpan);
    btn.addEventListener('click', () => {
      activeCategory = key;
      renderCategories();
      render();
    });
    els.catBar.append(btn);
  };

  addPill('all', '全部', videos.length);
  const validSavedCount = videos.filter(v => savedBvids.has(v.bvid)).length;
  addPill('__saved__', '已收藏', validSavedCount, 'saved-pill');

  for (const [cat, num] of sortedCats) {
    addPill(cat, cat, num);
  }
}

function createCoverElement(v) {
  const cover = document.createElement('div');
  cover.className = 'cover';

  const safeUrl = sanitizeCover(v.cover);
  const img = document.createElement('img');
  img.loading = 'lazy';
  img.referrerPolicy = 'no-referrer';
  img.alt = v.title;

  const buildFallback = () => {
    img.remove();
    const fb = document.createElement('div');
    fb.className = 'cover-fallback';
    fb.innerHTML = `<span>${v.category || 'LONGFORM'}</span><span>${v.bvid}</span>`;
    cover.prepend(fb);
  };

  if (safeUrl) {
    img.src = safeUrl;
    img.addEventListener('error', buildFallback, { once: true });
    cover.append(img);
  } else {
    buildFallback();
  }

  const scrim = document.createElement('div');
  scrim.className = 'cover-scrim';
  scrim.innerHTML = `<span class="play-reticle"><svg viewBox="0 0 16 16" width="14" height="14" fill="currentColor" aria-hidden="true"><polygon points="5,3 13.5,8 5,13"/></svg></span>`;

  const time = document.createElement('span');
  time.className = 'duration';
  time.textContent = v.partCount > 1 ? `${v.partCount}P · ${dur(v.duration)}` : dur(v.duration);

  cover.append(scrim, time);
  return cover;
}

function createCardElement(v, globalIdx, batchIdx) {
  const rankStr = String(globalIdx + 1).padStart(2, '0');
  const isSaved = savedBvids.has(v.bvid);
  const url = 'https://www.bilibili.com/video/' + encodeURIComponent(v.bvid);

  const isEpic = v.duration >= 3600;
  const isHit = v.views >= 1500000;

  const card = document.createElement('article');
  card.className = 'card';
  card.style.transitionDelay = `${Math.min(batchIdx, 8) * 34}ms`;

  const top = document.createElement('div');
  top.className = 'card-top';

  const topLeft = document.createElement('div');
  topLeft.className = 'card-top-left';
  const indexSpan = document.createElement('span');
  indexSpan.className = 'card-index';
  indexSpan.textContent = rankStr;
  const catSpan = document.createElement('span');
  catSpan.className = 'card-cat';
  catSpan.textContent = v.category || '精选';
  topLeft.append(indexSpan, catSpan);

  if (isEpic) {
    const flag = document.createElement('span');
    flag.className = 'card-flag';
    flag.textContent = '1h+ 长片';
    topLeft.append(flag);
  } else if (isHit) {
    const flag = document.createElement('span');
    flag.className = 'card-flag';
    flag.textContent = '高热播放';
    topLeft.append(flag);
  }

  const saveBtn = document.createElement('button');
  saveBtn.type = 'button';
  saveBtn.className = 'save-btn' + (isSaved ? ' saved' : '');
  saveBtn.dataset.bvid = v.bvid;
  saveBtn.title = isSaved ? '取消收藏' : '收藏片单';
  saveBtn.setAttribute('aria-label', isSaved ? '取消收藏' : '收藏片单');
  saveBtn.innerHTML = bookmarkSvg(isSaved);
  saveBtn.addEventListener('click', e => {
    e.preventDefault();
    e.stopPropagation();
    toggleSave(v.bvid);
  });

  top.append(topLeft, saveBtn);

  const a = document.createElement('a');
  a.className = 'card-link';
  a.href = url;
  a.target = '_blank';
  a.rel = 'noopener noreferrer';

  const cover = createCoverElement(v);

  const bodyWrap = document.createElement('div');
  bodyWrap.className = 'card-body-wrap';

  const title = document.createElement('h3');
  title.className = 'card-title';
  title.textContent = v.title;

  const meta = document.createElement('div');
  meta.className = 'card-meta';
  const author = document.createElement('span');
  author.className = 'card-author';
  author.textContent = v.author;
  const views = document.createElement('span');
  views.className = 'card-views';
  views.textContent = `${fmt(v.views)} 播放 · ${formatDate(v.published)}`;
  meta.append(author, views);

  const foot = document.createElement('div');
  foot.className = 'card-foot';
  const scoreRow = document.createElement('div');
  scoreRow.className = 'card-score-row';
  scoreRow.innerHTML = `<span class="score-val">质量因子：${score(v).toFixed(2)}</span><span>粉丝 ${fmt(v.followers)}</span>`;
  const partInfo = v.partCount ? `${v.partCount} P，平均 ${dur(Math.round(v.duration / v.partCount))}` : '分 P 数待核实，暂按 1 P 计分';
  scoreRow.title = `${topic(v)}权重 ×${v.topicWeight.toFixed(2)} · UP 主收录 ${v.creatorCount} 条 ×${v.creatorWeight.toFixed(2)} · ${partInfo}`;
  foot.append(scoreRow);

  bodyWrap.append(title, meta, foot);
  a.append(cover, bodyWrap);

  const listSaveSlot = document.createElement('div');
  listSaveSlot.className = 'list-save-slot';
  const listSaveBtn = saveBtn.cloneNode(true);
  listSaveBtn.addEventListener('click', e => {
    e.preventDefault();
    e.stopPropagation();
    toggleSave(v.bvid);
  });
  listSaveSlot.append(listSaveBtn);

  card.append(top, a, listSaveSlot);
  return card;
}

function initCardObserver() {
  if (cardObserver) cardObserver.disconnect();
  if (!('IntersectionObserver' in window)) return;
  cardObserver = new IntersectionObserver(
    entries => {
      for (const entry of entries) {
        if (entry.isIntersecting) {
          entry.target.classList.add('is-visible');
          cardObserver.unobserve(entry.target);
        }
      }
    },
    { rootMargin: '60px 0px', threshold: 0.03 }
  );
}

function observeCard(card) {
  if (cardObserver) {
    cardObserver.observe(card);
  } else {
    card.classList.add('is-visible');
  }
}

function updateStreamFooter() {
  if (!currentFiltered.length) {
    els.streamMsg.textContent = '';
    els.backTop.hidden = true;
    return;
  }
  if (renderedCount < currentFiltered.length) {
    els.streamMsg.textContent = `下滑自动加载更多 (${renderedCount} / ${currentFiltered.length})`;
    els.backTop.hidden = true;
  } else {
    els.streamMsg.textContent = `— 已呈现全部 ${currentFiltered.length} 部长视频 —`;
    els.backTop.hidden = currentFiltered.length <= 6;
  }
}

function appendNextBatch() {
  if (renderedCount >= currentFiltered.length) {
    updateStreamFooter();
    return;
  }
  const slice = currentFiltered.slice(renderedCount, renderedCount + BATCH_SIZE);
  const frag = document.createDocumentFragment();
  slice.forEach((v, idx) => {
    const globalIdx = renderedCount + idx;
    const card = createCardElement(v, globalIdx, idx);
    frag.append(card);
    observeCard(card);
  });
  els.grid.append(frag);
  renderedCount += slice.length;
  updateStreamFooter();
}

function render() {
  const [start, end] = publicationBounds();
  const hasFilters = Boolean(query) || activeCategory !== 'all' || els.dateRange.value !== 'all';
  els.clearFilters.hidden = !hasFilters;
  els.searchClear.hidden = !query;

  if (start >= end) {
    currentFiltered = [];
    renderedCount = 0;
    els.grid.replaceChildren();
    els.count.textContent = '找到 0 部长视频';
    els.status.textContent = '开始日期必须早于或等于结束日期。';
    updateStreamFooter();
    return;
  }

  currentFiltered = videos
    .filter(v => {
      if (v.published < start || v.published >= end) return false;
      if (activeCategory === '__saved__' && !savedBvids.has(v.bvid)) return false;
      if (activeCategory !== 'all' && activeCategory !== '__saved__' && (v.category || '其他') !== activeCategory) return false;
      if (query) {
        const hay = `${v.title} ${v.author} ${v.category || ''}`.toLowerCase();
        if (!hay.includes(query)) return false;
      }
      return true;
    })
    .sort((a, b) => {
      if (sort === 'score') return score(b) - score(a);
      return b[sort] - a[sort];
    });

  els.count.textContent = `当前筛选共 ${currentFiltered.length} 部长视频`;
  renderedCount = 0;
  initCardObserver();
  els.grid.replaceChildren();

  if (!currentFiltered.length) {
    if (activeCategory === '__saved__') {
      els.status.textContent = '收藏片单还是空的，点击任意视频右上角书签即可加入稍后再看。';
    } else if (videos.length) {
      els.status.textContent = '当前筛选条件下没有符合条件的长视频。';
    } else {
      els.status.textContent = '暂无符合条件的视频，请等待采集完成。';
    }
    updateStreamFooter();
    return;
  }

  els.status.textContent = '';
  appendNextBatch();
}

function setupInfiniteScroll() {
  if (sentinelObserver) sentinelObserver.disconnect();
  if (!('IntersectionObserver' in window)) return;
  sentinelObserver = new IntersectionObserver(
    entries => {
      for (const entry of entries) {
        if (entry.isIntersecting && renderedCount < currentFiltered.length) {
          appendNextBatch();
        }
      }
    },
    { rootMargin: '360px 0px' }
  );
  sentinelObserver.observe(els.scrollSentinel);
}

function hydrateData(data) {
  videos = (Array.isArray(data.videos) ? data.videos : []).filter(
    v =>
      !excludedCategories.has(v.category) &&
      !excludedTitle.test(v.title) &&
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
  assignWeights(videos);
  els.countPill.textContent = `${videos.length} 部收录`;
  els.updated.textContent = data.updated
    ? '更新于 ' +
      new Date(data.updated * 1000).toLocaleString('zh-CN', {
        month: '2-digit',
        day: '2-digit',
        hour: '2-digit',
        minute: '2-digit'
      })
    : '等待首次采集';
  renderCategories();
  render();
}

/* Drawer Controls */
function openDrawer() {
  els.drawerBackdrop.hidden = false;
  els.drawer.hidden = false;
  requestAnimationFrame(() => {
    els.drawerBackdrop.classList.add('open');
    els.drawer.classList.add('open');
  });
}

function closeDrawer() {
  els.drawerBackdrop.classList.remove('open');
  els.drawer.classList.remove('open');
  setTimeout(() => {
    els.drawerBackdrop.hidden = true;
    els.drawer.hidden = true;
  }, 320);
}

/* Event Listeners */
els.sortTabs.querySelectorAll('button').forEach(btn => {
  btn.addEventListener('click', () => {
    els.sortTabs.querySelectorAll('button').forEach(b => {
      b.classList.remove('active');
      b.setAttribute('aria-selected', 'false');
    });
    btn.classList.add('active');
    btn.setAttribute('aria-selected', 'true');
    sort = btn.dataset.sort;
    updateTabIndicator();
    render();
  });
});

els.search.addEventListener('input', e => {
  query = e.target.value.trim().toLowerCase();
  render();
});

els.searchClear.addEventListener('click', () => {
  els.search.value = '';
  query = '';
  render();
  els.search.focus();
});

for (const field of [els.dateRange, els.dateFrom, els.dateTo]) {
  field.addEventListener('change', () => {
    els.customDates.hidden = els.dateRange.value !== 'custom';
    render();
  });
}

els.dateReset.addEventListener('click', () => {
  els.dateRange.value = 'all';
  els.dateFrom.value = '';
  els.dateTo.value = '';
  els.customDates.hidden = true;
  render();
});

els.clearFilters.addEventListener('click', () => {
  query = '';
  els.search.value = '';
  activeCategory = 'all';
  els.dateRange.value = 'all';
  els.dateFrom.value = '';
  els.dateTo.value = '';
  els.customDates.hidden = true;
  renderCategories();
  render();
});

els.brandReset.addEventListener('click', e => {
  e.preventDefault();
  window.scrollTo({ top: 0, behavior: 'smooth' });
  els.clearFilters.click();
});

els.backTop.addEventListener('click', () => {
  window.scrollTo({ top: 0, behavior: 'smooth' });
});

els.viewToggle.addEventListener('click', () => {
  applyViewMode(viewMode === 'grid' ? 'list' : 'grid');
  render();
});

els.themeToggle.addEventListener('click', () => {
  const cur = document.documentElement.getAttribute('data-theme');
  applyTheme(cur === 'darkroom' ? 'paper' : 'darkroom');
});

els.aboutOpen.addEventListener('click', openDrawer);
els.footerAbout.addEventListener('click', openDrawer);
els.drawerClose.addEventListener('click', closeDrawer);
els.drawerBackdrop.addEventListener('click', closeDrawer);

document.addEventListener('keydown', e => {
  if (
    e.key === '/' &&
    document.activeElement !== els.search &&
    !['INPUT', 'TEXTAREA', 'SELECT'].includes(document.activeElement.tagName)
  ) {
    e.preventDefault();
    els.search.focus();
  } else if (e.key === 'Escape') {
    if (!els.drawer.hidden) {
      closeDrawer();
    } else if (document.activeElement === els.search && els.search.value) {
      els.searchClear.click();
    } else if (document.activeElement === els.search) {
      els.search.blur();
    }
  }
});

let scrollTicking = false;
window.addEventListener(
  'scroll',
  () => {
    if (!scrollTicking) {
      requestAnimationFrame(() => {
        const h = document.documentElement.scrollHeight - window.innerHeight;
        const ratio = h > 0 ? Math.min(1, Math.max(0, window.scrollY / h)) : 0;
        els.scrollProgress.style.transform = `scaleX(${ratio})`;
        scrollTicking = false;
      });
      scrollTicking = true;
    }
  },
  { passive: true }
);

window.addEventListener('resize', updateTabIndicator);

/* Boot */
loadPreferences();
setupInfiniteScroll();
updateTabIndicator();
requestAnimationFrame(updateTabIndicator);
window.addEventListener('load', updateTabIndicator);
if (document.fonts && document.fonts.ready) {
  document.fonts.ready.then(updateTabIndicator);
}

function fetchJsonWithTimeout(url, timeoutMs = 5000) {
  const controller = typeof AbortController !== 'undefined' ? new AbortController() : null;
  const timer = controller ? setTimeout(() => controller.abort(), timeoutMs) : null;
  const opts = { cache: 'no-cache' };
  if (controller) opts.signal = controller.signal;
  return fetch(url, opts)
    .then(r => {
      if (!r.ok) throw new Error('HTTP ' + r.status);
      return r.json();
    })
    .then(data => {
      if (!data || !Array.isArray(data.videos)) throw new Error('Invalid payload');
      return data;
    })
    .finally(() => {
      if (timer) clearTimeout(timer);
    });
}

if (window.__EMBEDDED_VIDEOS__) {
  hydrateData(window.__EMBEDDED_VIDEOS__);
} else {
  try {
    const cachedRaw = readStorage(STORAGE_KEYS.cache, '');
    if (cachedRaw) {
      const cachedData = JSON.parse(cachedRaw);
      if (cachedData && Array.isArray(cachedData.videos) && cachedData.videos.length) {
        hydrateData(cachedData);
      }
    }
  } catch (_) {}
}

fetchJsonWithTimeout(DATA_URL)
  .then(data => {
    hydrateData(data);
    try {
      writeStorage(STORAGE_KEYS.cache, JSON.stringify(data));
    } catch (_) {}
  })
  .catch(() => {
    if (!videos.length) {
      els.count.textContent = '数据暂不可用';
      els.countPill.textContent = '离线';
      els.status.textContent = '暂时无法读取片单，请稍后刷新重试。';
    }
  });
