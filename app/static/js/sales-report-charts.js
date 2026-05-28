(function () {
  'use strict';

  var chartInstances = {};
  var compareTags = [];
  var compareCache = null;
  var metricStates = { trend: { gross: true, net: true }, compare: { gross: true, net: true, count: false } };

  // ---- Utils ----
  function money(v) {
    return '¥' + Number(v).toLocaleString('zh-CN', { minimumFractionDigits: 2 });
  }
  function shortMoney(v) {
    var n = Number(v);
    if (Math.abs(n) >= 10000) return '¥' + (n / 10000).toFixed(1) + '万';
    return '¥' + n.toLocaleString('zh-CN', { minimumFractionDigits: 0 });
  }
  var isMobile = window.matchMedia('(max-width: 767.98px)').matches;
  var chartPalette = {
    revenue: '#2563eb',
    net: '#0f766e',
    count: '#64748b',
    revenueFill: 'rgba(37,99,235,0.08)',
    netFill: 'rgba(15,118,110,0.08)',
    barFill: 'rgba(37,99,235,0.72)',
    strokes: ['#2563eb','#0f766e','#d97706','#475569','#4f46e5','#15803d','#0e7490','#64748b'],
    fills: [
      'rgba(37,99,235,0.76)',
      'rgba(15,118,110,0.74)',
      'rgba(245,158,11,0.72)',
      'rgba(71,85,105,0.68)',
      'rgba(79,70,229,0.68)',
      'rgba(21,128,61,0.68)',
      'rgba(14,116,144,0.68)',
      'rgba(100,116,139,0.64)'
    ],
  };

  function destroyChart(key) {
    if (chartInstances[key]) { chartInstances[key].destroy(); chartInstances[key] = null; }
  }

  // ---- SessionStorage helpers ----
  function loadSetting(key, defaultVal) {
    try { var v = sessionStorage.getItem('sales-report:' + key); return v !== null ? JSON.parse(v) : defaultVal; }
    catch (_) { return defaultVal; }
  }
  function saveSetting(key, val) {
    try { sessionStorage.setItem('sales-report:' + key, JSON.stringify(val)); } catch (_) {}
  }
  function mergeSettingDefaults(saved, defaults) {
    var merged = Object.assign({}, defaults || {}, saved || {});
    if ((defaults && defaults.metrics) || (saved && saved.metrics)) {
      merged.metrics = Object.assign({}, (defaults && defaults.metrics) || {}, (saved && saved.metrics) || {});
    }
    return merged;
  }
  function loadSettingWithDefaults(key, defaults) {
    return mergeSettingDefaults(loadSetting(key, {}), defaults || {});
  }

  // ---- Render: Trend ----
  function renderTrend(data, options) {
    destroyChart('trend');
    var ctx = document.getElementById('trend-chart');
    if (!ctx) return;
    var trend = data.trend || [];
    var datasets = [];
    if (options.metrics.gross) datasets.push({
      label: '销售总额', data: trend.map(function(d){return Number(d.grossSales);}),
      borderColor: chartPalette.revenue, backgroundColor: chartPalette.revenueFill, fill: true, tension: 0.3,
      pointRadius: isMobile ? 1 : 3, pointHoverRadius: 5,
    });
    if (options.metrics.net) datasets.push({
      label: '实收净额', data: trend.map(function(d){return Number(d.netSales);}),
      borderColor: chartPalette.net, backgroundColor: chartPalette.netFill, fill: true, tension: 0.3,
      pointRadius: isMobile ? 1 : 3, pointHoverRadius: 5,
    });
    chartInstances.trend = new Chart(ctx, {
      type: 'line', data: { labels: trend.map(function(d){return d.date;}), datasets: datasets },
      options: {
        responsive: true, maintainAspectRatio: false,
        interaction: { intersect: false, mode: 'index' },
        plugins: { legend: { display: !isMobile, position: 'top' }, tooltip: { callbacks: { label: function(c){return c.dataset.label + ': ' + money(c.raw);} } } },
        scales: { x: { grid: { display: false } }, y: { ticks: { callback: shortMoney }, beginAtZero: true } },
      },
    });
  }

  // ---- Render: Compare ----
  function renderCompare(data, options) {
    destroyChart('compare');
    var ctx = document.getElementById('compare-chart');
    var emptyEl = document.getElementById('compare-empty');
    if (!ctx) return;
    var series = data.series || [];
    if (!series.length) { if (emptyEl) emptyEl.classList.remove('d-none'); return; }
    if (emptyEl) emptyEl.classList.add('d-none');

    var styles = [[], [5,5], [2,2]];
    var datasets = [];
    var allDates = [];
    series.forEach(function(s, si) {
      var color = chartPalette.strokes[si % chartPalette.strokes.length];
      s.data.forEach(function(d){ if (allDates.indexOf(d.date)===-1) allDates.push(d.date); });
      if (options.metrics.gross) datasets.push({
        label: s.label + ' · 总额', data: s.data.map(function(d){return Number(d.grossSales);}),
        borderColor: color, borderDash: styles[0], tension: 0.3,
        pointRadius: isMobile ? 1 : 2, pointHoverRadius: 4,
      });
      if (options.metrics.net) datasets.push({
        label: s.label + ' · 实收', data: s.data.map(function(d){return Number(d.netSales);}),
        borderColor: color, borderDash: styles[1], tension: 0.3,
        pointRadius: isMobile ? 1 : 2, pointHoverRadius: 4,
      });
      if (options.metrics.count) datasets.push({
        label: s.label + ' · 单数', data: s.data.map(function(d){return Number(d.orderCount);}),
        borderColor: color, borderDash: styles[2], tension: 0.3, yAxisID: 'yCount',
        pointRadius: isMobile ? 1 : 2, pointHoverRadius: 4,
      });
    });
    allDates.sort();
    chartInstances.compare = new Chart(ctx, {
      type: 'line', data: { labels: allDates, datasets: datasets },
      options: {
        responsive: true, maintainAspectRatio: false,
        interaction: { intersect: false, mode: 'index' },
        plugins: {
          legend: { display: !isMobile, position: 'top' },
          tooltip: { callbacks: { label: function(c){return c.dataset.label + ': ' + (c.dataset.yAxisID==='yCount' ? c.raw + ' 单' : money(c.raw));} } }
        },
        scales: {
          x: { grid: { display: false } },
          y: { ticks: { callback: shortMoney }, beginAtZero: true, position: 'left' },
          yCount: { display: options.metrics.count, position: 'right', grid: { drawOnChartArea: false }, beginAtZero: true,
            ticks: { callback: function(v){return v + '单';}, precision: 0 } },
        },
      },
    });
  }

  // ---- Render: Category Pie ----
  function renderCategoryPie(data, options) {
    destroyChart('categoryPie');
    var ctx = document.getElementById('category-pie-chart');
    if (!ctx) return;
    var cats = (data.category || []).slice();
    var topN = options.topN || 0;
    var slices = cats;
    if (topN > 0 && topN < cats.length) {
      slices = cats.slice(0, topN);
      var otherAmount = cats.slice(topN).reduce(function(s, c){return s + Number(c.actualAmount);}, 0);
      var otherCount = cats.slice(topN).reduce(function(s, c){return s + (c.orderCount||0);}, 0);
      var totalAmount = cats.reduce(function(s, c){return s + Number(c.actualAmount);}, 0);
      slices.push({ category: '其他', actualAmount: String(otherAmount), orderCount: otherCount, ratio: totalAmount ? ((otherAmount/totalAmount)*100).toFixed(1) : '0.0' });
    }
    var isAmount = options.displayMode === 'amount';
    chartInstances.categoryPie = new Chart(ctx, {
      type: 'doughnut', data: { labels: slices.map(function(d){return d.category;}), datasets: [{ data: slices.map(function(d){return Number(d.actualAmount);}), backgroundColor: chartPalette.fills.slice(0,slices.length), borderColor: '#fff', borderWidth: 2 }] },
      options: {
        responsive: true, maintainAspectRatio: false,
        plugins: { legend: { display: !isMobile, position: isMobile?'bottom':'right' },
          tooltip: { callbacks: { label: function(c){ var item = slices[c.dataIndex]; return item.category + ': ' + (isAmount ? money(c.raw) : item.ratio + '%'); } } } },
      },
    });
  }

  // ---- Render: Category Bar ----
  function renderCategoryBar(data, options) {
    destroyChart('categoryBar');
    var ctx = document.getElementById('category-bar-chart');
    if (!ctx) return;
    var cats = (data.category || []).slice();
    var sortKey = options.sortBy === 'orderCount' ? 'orderCount' : 'actualAmount';
    cats.sort(function(a,b){ return Number(b[sortKey]) - Number(a[sortKey]); });
    var topN = options.topN != null ? options.topN : 10;
    var display = cats.slice(0, topN);
    var isCount = sortKey === 'orderCount';
    chartInstances.categoryBar = new Chart(ctx, {
      type: 'bar', data: { labels: display.map(function(d){return d.category;}), datasets: [{ label: isCount?'订单数':'实收金额', data: display.map(function(d){return Number(d[sortKey]);}), backgroundColor: chartPalette.barFill, borderColor: chartPalette.revenue, borderWidth: 1 }] },
      options: {
        responsive: true, maintainAspectRatio: false, indexAxis: 'y',
        plugins: { legend: { display: false }, tooltip: { callbacks: { label: function(c){ return isCount ? c.raw + ' 单' : money(c.raw); } } } },
        scales: { x: { ticks: { callback: isCount?function(v){return v+'单';}:shortMoney }, beginAtZero: true }, y: { grid: { display: false } } },
      },
    });
  }

  // ---- Render: Member Level ----
  function renderMemberLevel(data, options) {
    destroyChart('memberLevel');
    var ctx = document.getElementById('member-level-chart');
    if (!ctx) return;
    var levels = data.memberLevel || [];
    var slices = levels.slice();
    if (options.displayMode === 'allMembers') {
      var memberTotal = levels.filter(function(l){return l.level!=='散客';}).reduce(function(s,l){return s+Number(l.amount);},0);
      var nonMember = levels.filter(function(l){return l.level==='散客';}).reduce(function(s,l){return s+Number(l.amount);},0);
      var tot = memberTotal + nonMember;
      slices = [
        { level: '会员', amount: String(memberTotal), ratio: tot?((memberTotal/tot)*100).toFixed(1):'0.0' },
        { level: '散客', amount: String(nonMember), ratio: tot?((nonMember/tot)*100).toFixed(1):'0.0' },
      ];
    }
    chartInstances.memberLevel = new Chart(ctx, {
      type: 'doughnut', data: { labels: slices.map(function(d){return d.level;}), datasets: [{ data: slices.map(function(d){return Number(d.amount);}), backgroundColor: chartPalette.fills.slice(0,slices.length), borderColor: '#fff', borderWidth: 2 }] },
      options: {
        responsive: true, maintainAspectRatio: false,
        plugins: { legend: { display: !isMobile, position: isMobile?'bottom':'right' },
          tooltip: { callbacks: { label: function(c){ var item = slices[c.dataIndex]; var vm = options.valueMode || 'both';
        if (vm === 'amount') return item.level + ': ' + money(c.raw);
        if (vm === 'ratio') return item.level + ': ' + item.ratio + '%';
        return item.level + ': ' + money(c.raw) + ' (' + item.ratio + '%)'; } } } },
      },
    });
  }

  // ---- Exposed API ----
  window.SalesReportCharts = {
    renderTrend: renderTrend,
    renderCompare: renderCompare,
    renderCategoryPie: renderCategoryPie,
    renderCategoryBar: renderCategoryBar,
    renderMemberLevel: renderMemberLevel,
    downloadChart: function(canvasId, filename) {
      var canvas = document.getElementById(canvasId);
      if (!canvas) return;
      var now = new Date();
      var ts = now.getFullYear()+String(now.getMonth()+1).padStart(2,'0')+String(now.getDate()).padStart(2,'0')+'_'+String(now.getHours()).padStart(2,'0')+String(now.getMinutes()).padStart(2,'0')+String(now.getSeconds()).padStart(2,'0');
      var link = document.createElement('a');
      link.download = filename + '_' + ts + '.png';
      link.href = canvas.toDataURL('image/png');
      document.body.appendChild(link); link.click(); document.body.removeChild(link);
    },
  };

  // ---- Initialization ----
  function init() {
    Chart.defaults.font.family = 'inherit';
    Chart.defaults.font.size = isMobile ? 11 : 12;
    Chart.defaults.color = '#6c757d';

    var chartDataEl = document.getElementById('chart-data');
    if (!chartDataEl) return;
    var chartData;
    try { chartData = JSON.parse(chartDataEl.textContent); } catch(_) { return; }

    // Restore metric states from sessionStorage
    var trendCardSettings = loadSettingWithDefaults('settings:trend-chart-card', { metrics: metricStates.trend });
    if (trendCardSettings.metrics) {
      metricStates.trend = Object.assign(metricStates.trend, trendCardSettings.metrics);
    }
    var compareCardSettings = loadSettingWithDefaults('settings:compare-chart-card', { metrics: metricStates.compare });
    if (compareCardSettings.metrics) {
      metricStates.compare = Object.assign(metricStates.compare, compareCardSettings.metrics);
    }

    // Trend
    var trendOpts = loadSettingWithDefaults('settings:trend-chart-card', { granularity: chartData.granularity||'day', metrics: metricStates.trend });
    renderTrend(chartData, trendOpts);

    // Category pie
    var pieOpts = loadSettingWithDefaults('settings:category-pie-chart-card', { displayMode: 'ratio', topN: 0 });
    renderCategoryPie(chartData, pieOpts);

    // Category bar
    var barOpts = loadSettingWithDefaults('settings:category-bar-chart-card', { topN: 10, sortBy: 'amount' });
    renderCategoryBar(chartData, barOpts);

    // Member level
    var mlOpts = loadSettingWithDefaults('settings:member-level-chart-card', { displayMode: 'byLevel', valueMode: 'both' });
    renderMemberLevel(chartData, mlOpts);

    // Compare: load tags
    compareTags = loadSetting('compare-tags', []);
    restoreCompareTags();
    if (compareTags.length) fetchCompare();

    // Visibility
    restoreVisibility();

    // Sync gear panel UI with saved settings
    syncSettingsUI();
  }

  // ---- Visibility ----
  function getChartBody(card) {
    // The chart canvas is in the last .card-body (skip settings panel .card-body)
    var bodies = card.querySelectorAll('.card-body');
    return bodies.length ? bodies[bodies.length - 1] : null;
  }

  function restoreVisibility() {
    document.querySelectorAll('.chart-eye-btn').forEach(function(btn){
      var cardId = btn.getAttribute('data-chart-vis');
      var card = document.getElementById(cardId);
      if (!card) return;
      var vis = loadSetting('vis:' + cardId, true);
      var body = getChartBody(card);
      if (body) body.style.display = vis ? '' : 'none';
    });
  }

  document.addEventListener('click', function(e){
    var btn = e.target.closest('.chart-eye-btn');
    if (!btn) return;
    var cardId = btn.getAttribute('data-chart-vis');
    var card = document.getElementById(cardId);
    if (!card) return;
    var body = getChartBody(card);
    if (!body) return;
    var vis = body.style.display === 'none';
    body.style.display = vis ? '' : 'none';
    saveSetting('vis:' + cardId, vis);
  });

  // ---- Sync UI controls from sessionStorage ----
  function syncSettingsUI() {
    var map = {
      'trend-chart-card': 'trend', 'compare-chart-card': 'compare',
      'category-pie-chart-card': 'categoryPie', 'category-bar-chart-card': 'categoryBar',
      'member-level-chart-card': 'memberLevel'
    };
    Object.keys(map).forEach(function(cardId){
      var settings = loadSettingWithDefaults('settings:' + cardId, {});
      var card = document.getElementById(cardId);
      if (!card) return;
      // Set select values
      card.querySelectorAll('[data-chart-setting]').forEach(function(el){
        var key = el.getAttribute('data-key');
        if (settings[key] !== undefined) {
          if (el.type === 'number') el.value = settings[key];
          else el.value = settings[key];
        }
      });
      // Set metric checkboxes
      card.querySelectorAll('.chart-metric-toggle').forEach(function(cb){
        var chartKey = cb.getAttribute('data-chart');
        var metric = cb.getAttribute('data-metric');
        if (metricStates[chartKey] && metricStates[chartKey][metric] !== undefined) {
          cb.checked = metricStates[chartKey][metric];
        }
      });
    });
  }

  // ---- Gear panel: save/apply settings ----
  document.addEventListener('change', function(e){
    var el = e.target;

    // Metric toggle
    if (el.classList.contains('chart-metric-toggle')) {
      var chart = el.getAttribute('data-chart');
      var metric = el.getAttribute('data-metric');
      if (!metricStates[chart]) metricStates[chart] = {};
      metricStates[chart][metric] = el.checked;
      saveChartMetricState(chart);
      if (chart === 'trend') {
        reRenderTrend();
      } else if (chart === 'compare') {
        if (compareCache) renderCompare(compareCache, { metrics: metricStates.compare, granularity: compareCache._granularity||'day' });
      }
    }

    // Settings select/number
    if (el.hasAttribute('data-chart-setting')) {
      var chartKey = el.getAttribute('data-chart-setting');
      var key = el.getAttribute('data-key');
      var val = el.type === 'number' ? parseInt(el.value,10) : el.value;
      if (el.type === 'number' && (isNaN(val) || val < 0)) val = 0;
      var cardId = resolveCardId(chartKey);
      var allSettings = loadSettingWithDefaults('settings:' + cardId, {});
      allSettings[key] = val;
      saveSetting('settings:' + cardId, allSettings);

      var chartDataEl = document.getElementById('chart-data');
      var chartData;
      try { chartData = JSON.parse(chartDataEl.textContent); } catch(_) { chartData = null; }

      switch (chartKey) {
        case 'trend':
          if (key === 'granularity') fetchTrend(val); else reRenderTrend();
          break;
        case 'compare':
          if (key === 'granularity') { if (compareTags.length) fetchCompare(val); }
          break;
        case 'categoryPie':
          if (chartData) renderCategoryPie(chartData, allSettings);
          break;
        case 'categoryBar':
          if (chartData) renderCategoryBar(chartData, allSettings);
          break;
        case 'memberLevel':
          if (chartData) renderMemberLevel(chartData, allSettings);
          break;
      }
    }
  });

  // Number inputs: update on input (not just change/blur)
  document.addEventListener('input', function(e){
    var el = e.target;
    if (el.hasAttribute('data-chart-setting') && el.type === 'number') {
      var chartKey = el.getAttribute('data-chart-setting');
      var key = el.getAttribute('data-key');
      var val = parseInt(el.value, 10);
      if (isNaN(val) || val < 0) val = 0;
      var cardId = resolveCardId(chartKey);
      var allSettings = loadSettingWithDefaults('settings:' + cardId, {});
      allSettings[key] = val;
      saveSetting('settings:' + cardId, allSettings);
      var chartDataEl = document.getElementById('chart-data');
      var chartData;
      try { chartData = JSON.parse(chartDataEl.textContent); } catch (_) { chartData = null; }
      if (chartKey === 'categoryPie') {
        if (chartData) renderCategoryPie(chartData, allSettings);
      } else if (chartKey === 'categoryBar') {
        if (chartData) renderCategoryBar(chartData, allSettings);
      }
    }
  });

  function resolveCardId(chartKey) {
    var map = { trend: 'trend-chart-card', compare: 'compare-chart-card', categoryPie: 'category-pie-chart-card', categoryBar: 'category-bar-chart-card', memberLevel: 'member-level-chart-card' };
    return map[chartKey] || chartKey;
  }

  function saveChartMetricState(chart) {
    var cardId = resolveCardId(chart);
    var allSettings = loadSettingWithDefaults('settings:' + cardId, {});
    allSettings.metrics = Object.assign({}, metricStates[chart]);
    saveSetting('settings:' + cardId, allSettings);
  }

  function reRenderTrend() {
    var chartDataEl = document.getElementById('chart-data');
    var chartData;
    try { chartData = JSON.parse(chartDataEl.textContent); } catch(_) { return; }
    var opts = loadSettingWithDefaults('settings:trend-chart-card', { metrics: metricStates.trend });
    renderTrend(chartData, opts);
  }

  function fetchTrend(granularity) {
    var params = new URLSearchParams(window.location.search);
    params.set('granularity', granularity);
    fetch('/reports/sales/trend?' + params.toString(), { headers: { 'Accept': 'application/json' } })
      .then(function(r){ return r.json(); })
      .then(function(d){
        var opts = loadSettingWithDefaults('settings:trend-chart-card', { metrics: metricStates.trend });
        opts.metrics = Object.assign({}, metricStates.trend);
        renderTrend(d, opts);
      });
  }

  // ---- Compare tag selector ----
  function restoreCompareTags() {
    var container = document.getElementById('compare-tags');
    if (!container) return;
    container.innerHTML = '';
    compareTags.forEach(function(tag, idx){
      var badge = document.createElement('span');
      badge.className = 'badge bg-primary me-1 mb-1 compare-tag';
      badge.style.cursor = 'pointer';
      badge.innerHTML = tag.label + ' &times;';
      badge.addEventListener('click', function(){ removeCompareTag(idx); });
      container.appendChild(badge);
    });
  }

  function addCompareTag(type, id, label) {
    if (compareTags.some(function(t){return t.type===type && t.id===id;})) return;
    compareTags.push({ type: type, id: id, label: label });
    saveSetting('compare-tags', compareTags);
    restoreCompareTags();
    fetchCompare();
  }

  function removeCompareTag(idx) {
    compareTags.splice(idx, 1);
    saveSetting('compare-tags', compareTags);
    restoreCompareTags();
    if (compareTags.length) fetchCompare();
    else { destroyChart('compare'); var empty = document.getElementById('compare-empty'); if (empty) empty.classList.remove('d-none'); compareCache = null; }
  }

  function fetchCompare(granularity) {
    var g = granularity || loadSettingWithDefaults('settings:compare-chart-card', { granularity: 'day' }).granularity || 'day';
    var params = new URLSearchParams(window.location.search);
    params.set('granularity', g);
    params.delete('items');
    compareTags.forEach(function(t){ params.append('items', (t.type==='product'?'p:':'b:') + t.id); });
    fetch('/reports/sales/compare?' + params.toString(), { headers: { 'Accept': 'application/json' } })
      .then(function(r){ return r.json(); })
      .then(function(d){
        d._granularity = g;
        compareCache = d;
        renderCompare(d, { metrics: Object.assign({}, metricStates.compare), granularity: g });
      });
  }

  // ---- Search input handler ----
  document.addEventListener('input', function(e){
    if (e.target.id !== 'compare-search') return;
    var q = (e.target.value || '').trim().toLowerCase();
    var dropdown = document.getElementById('compare-search-dropdown');
    if (!dropdown) return;
    if (!q) { dropdown.classList.add('d-none'); return; }
    var lookupEl = document.getElementById('lookup-data');
    var lookup;
    try { lookup = JSON.parse(lookupEl.textContent); } catch(_) { dropdown.classList.add('d-none'); return; }
    var results = [];
    (lookup.products||[]).forEach(function(p){
      if (p.name.toLowerCase().indexOf(q)!==-1 || p.id.toLowerCase().indexOf(q)!==-1)
        results.push({ label: p.name + ' (' + p.id + ')', type: 'product', id: p.id });
    });
    (lookup.batches||[]).forEach(function(b){
      if (b.id.toLowerCase().indexOf(q)!==-1 || (b.productName||'').toLowerCase().indexOf(q)!==-1)
        results.push({ label: (b.productName||'') + ' - ' + b.id, type: 'batch', id: b.id });
    });
    dropdown.innerHTML = '';
    results.slice(0, 10).forEach(function(r){
      var li = document.createElement('li');
      li.className = 'list-group-item list-group-item-action py-1 small';
      li.style.cursor = 'pointer';
      li.textContent = r.label;
      li.addEventListener('click', function(){
        addCompareTag(r.type, r.id, r.label);
        dropdown.classList.add('d-none');
        e.target.value = '';
      });
      dropdown.appendChild(li);
    });
    dropdown.classList.toggle('d-none', results.length === 0);
  });

  // Close dropdown on outside click
  document.addEventListener('click', function(e){
    var dropdown = document.getElementById('compare-search-dropdown');
    if (!dropdown) return;
    if (!e.target.closest('#compare-search') && !e.target.closest('#compare-search-dropdown'))
      dropdown.classList.add('d-none');
  });

  // ---- Init on DOM ready ----
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();
