/* 舞萌 DX 区块：读 maimai.json 画卡片。中英文案跟着 <html lang> 切换。 */
(function () {
  var root = document.getElementById('mai-root');
  if (!root) return;
  var T = {
    zh: { b15: 'B15 合计', b35: 'B35 合计', s: 'S 以上', ss: 'SS 以上', new: 'Best 15 · 现版本', old: 'Best 35 · 旧版本',
          since: function (md, n) { return md + ' 入坑 · 舞萌痴第 ' + n + ' 天'; }, more: '展开全部 50 首', less: '收起', src: '数据来自落雪查分器 · 更新于 ', fail: '舞萌成绩暂时加载不出来' },
    en: { b15: 'B15 total', b35: 'B35 total', s: 'S or above', ss: 'SS or above', new: 'Best 15 · current version', old: 'Best 35 · older versions',
          since: function (md, n) { return 'maimai addict since ' + md + ' · day ' + n; }, more: 'Show all 50', less: 'Show less', src: 'Data from the Lxns maimai DX tracker · updated ', fail: 'Could not load maimai scores' }
  };
  var data = null, all = false;
  function t(k) { return (T[(document.documentElement.lang || 'zh').slice(0, 2)] || T.zh)[k]; }
  function esc(s) { return String(s).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; }); }
  function tier(r) {
    var l = [[15000, 'linear-gradient(90deg,#ff5f6d,#ffc371,#47e5bc,#6a82fb)'], [14500, '#57b8d0'], [14000, '#d4a017'], [13000, '#9aa6b2'],
             [12000, '#b0704a'], [10000, '#9b59d0'], [7000, '#e2455a'], [4000, '#e0a91b'], [2000, '#3bb36b'], [1000, '#3b8fe0'], [0, '#8a8a9e']];
    for (var i = 0; i < l.length; i++) if (r >= l[i][0]) return l[i][1];
  }
  function tile(s) {
    return '<div class="mai-tile" style="background-image:url(' + esc(s.jacket) + ')" title="' + esc(s.title) + (s.type === 'dx' ? ' [DX]' : ' [STD]') + '">' +
      '<span class="mai-t">' + esc(s.title) + '</span><span class="mai-lv ' + esc(s.difficulty) + '">' + Number(s.level_value).toFixed(1) + '</span>' +
      '<span class="mai-a">' + Number(s.achievements).toFixed(4) + '%</span><span class="mai-r">Rating ' + s.dx_rating + '</span>' +
      '<span class="mai-rk">' + esc(s.rank) + '</span></div>';
  }
  // 入坑天数：按北京时间算，入坑当天算第 1 天
  function sinceLine(iso) {
    if (!iso) return '';
    var p = iso.split('-').map(Number), start = Date.UTC(p[0], p[1] - 1, p[2]);
    var now = new Date(Date.now() + 8 * 3600e3), today = Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), now.getUTCDate());
    var n = Math.floor((today - start) / 864e5) + 1;
    var zh = (document.documentElement.lang || 'zh').slice(0, 2) !== 'en';
    var md = zh ? p[1] + '/' + p[2] : ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'][p[1] - 1] + ' ' + p[2];
    return '<div class="mai-since">' + t('since')(md, n) + '</div>';
  }
  // 更新时间统一显示成北京时间
  function when(v) {
    var d = new Date(v);
    if (isNaN(d)) return String(v || '').replace('T', ' ').slice(0, 16);
    var b = new Date(d.getTime() + 8 * 3600e3), z = function (n) { return (n < 10 ? '0' : '') + n; };
    return b.getUTCFullYear() + '-' + z(b.getUTCMonth() + 1) + '-' + z(b.getUTCDate()) + ' ' + z(b.getUTCHours()) + ':' + z(b.getUTCMinutes());
  }
  function grid(list) { return '<div class="mai-grid">' + list.map(tile).join('') + '</div>'; }
  // 收起时每组只显示两整行，列数跟着屏幕宽度变
  function fold() {
    root.querySelectorAll('.mai-grid').forEach(function (g) {
      var cols = getComputedStyle(g).gridTemplateColumns.split(' ').length || 1;
      Array.prototype.forEach.call(g.children, function (el, i) { el.hidden = !all && i >= cols * 2; });
    });
  }
  function draw() {
    if (!data) return;
    var p = data.player, m = data.summary;
    root.innerHTML =
      '<div class="mai-head"><div class="mai-icon" style="background-image:url(' + esc(p.icon) + ')"></div>' +
      '<div><div class="mai-name">' + esc(String(p.name).normalize('NFKC')) + '</div><span class="mai-trophy">' + esc(p.trophy) + '</span>' + sinceLine(p.since || '2026-11-23') + '</div>' +
      '<div class="mai-rating"><b style="background:' + tier(p.rating) + '">' + p.rating + '</b><small>DX Rating · ☆×' + p.star + '</small></div></div>' +
      '<div class="mai-stats"><div><b>' + m.b15_total + '</b><span>' + t('b15') + '</span></div><div><b>' + m.b35_total + '</b><span>' + t('b35') + '</span></div>' +
      '<div><b>' + m.count_ge_97 + '</b><span>' + t('s') + '</span></div><div><b>' + m.count_ge_99 + '</b><span>' + t('ss') + '</span></div></div>' +
      '<div class="mai-sub">' + t('new') + '</div>' + grid(data.b15) +
      '<div class="mai-sub">' + t('old') + '</div>' + grid(data.b35) +
      '<button type="button" class="mai-more">' + (all ? t('less') : t('more')) + '</button>' +
      '<div class="mai-foot">' + t('src') + esc(when(data.updated_at)) + '</div>';
    root.querySelector('.mai-more').onclick = function () { all = !all; draw(); };
    fold();
  }
  window.addEventListener('resize', fold);
  new MutationObserver(draw).observe(document.documentElement, { attributes: true, attributeFilter: ['lang'] });
  if (window.MAIMAI_DATA) { data = window.MAIMAI_DATA; draw(); return; }
  // 先读实时接口，读不到就用静态文件；页面开着时每 2 分钟刷新一次
  var srcs = (root.getAttribute('data-src') || 'assets/data/maimai.json').split(',');
  function load(i) {
    i = i || 0;
    if (i >= srcs.length) { if (!data) root.textContent = t('fail'); return; }
    fetch(srcs[i].trim(), { cache: 'no-cache' })
      .then(function (r) { if (!r.ok) throw 0; return r.json(); })
      .then(function (d) { data = d; draw(); })
      .catch(function () { load(i + 1); });
  }
  load();
  setInterval(function () { if (!document.hidden) load(); }, 120000);
})();
