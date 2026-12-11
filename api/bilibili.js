// Vercel serverless function. Only fixed Bilibili data endpoints are exposed.
module.exports = async function handler(req, res) {
  res.setHeader('Access-Control-Allow-Origin', 'https://lzq1206.github.io');
  res.setHeader('Vary', 'Origin');
  res.setHeader('Cache-Control', 'public, max-age=300, s-maxage=300');
  if (req.method !== 'GET') return res.status(405).json({error:'Method not allowed'});
  let upstream;
  if (req.query.kind === 'popular') {
    const page = Number(req.query.page || 1);
    if (!Number.isInteger(page) || page < 1 || page > 10) return res.status(400).json({error:'Invalid page'});
    upstream = 'https://api.bilibili.com/x/web-interface/popular?ps=50&pn=' + page;
  } else if (req.query.kind === 'followers') {
    const mid = req.query.mid;
    if (typeof mid !== 'string' || !/^[1-9][0-9]{0,15}$/.test(mid)) return res.status(400).json({error:'Invalid mid'});
    upstream = 'https://api.bilibili.com/x/relation/stat?vmid=' + mid;
  } else return res.status(404).json({error:'Not found'});
  try {
    const response = await fetch(upstream, {headers:{'User-Agent':'Mozilla/5.0','Referer':'https://www.bilibili.com/'},signal:AbortSignal.timeout(12000)});
    if (!response.ok) throw new Error('B站接口 HTTP ' + response.status);
    const json = await response.json();
    if (json.code !== 0 || !json.data) throw new Error('B站接口不可用或限制访问');
    if (req.query.kind === 'followers') {
      if (!Number.isFinite(json.data.follower) || json.data.follower < 0) throw new Error('粉丝数不可用');
      return res.status(200).json({followers:json.data.follower});
    }
    if (!Array.isArray(json.data.list)) throw new Error('B站返回的数据格式异常');
    return res.status(200).json({items:json.data.list.map(v => ({id:v.bvid,title:v.title,cover:v.pic,author:v.owner?.name,mid:v.owner?.mid,duration:v.duration,views:v.stat?.view,published:v.pubdate})).filter(v => /^BV[0-9A-Za-z]+$/.test(v.id || '') && typeof v.title === 'string' && typeof v.author === 'string' && Number.isFinite(v.duration) && Number.isFinite(v.views) && Number.isFinite(v.published) && Number.isSafeInteger(v.mid))});
  } catch (_) {
    res.setHeader('Cache-Control', 'no-store');
    return res.status(502).json({error:'B站接口暂不可用，可能是网络或访问限制'});
  }
};
