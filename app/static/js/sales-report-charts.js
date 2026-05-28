(function () {
  'use strict';

  var chartInstances = {};
  var chartDataCache = {};
  var compareTags = [];
  var compareCache = null;
  var lookupTimer = null;
  var metricStates = {
    trend: { gross: true, net: true },
    compare: { gross: true, net: true, count: false },
  };

  var isMobile = window.matchMedia('(max-width: 767.98px)').matches;
  var chartPalette = {
    revenue: '#2563eb',
    net: '#0f766e',
    count: '#64748b',
    revenueFill: 'rgba(37,99,235,0.08)',
    netFill: 'rgba(15,118,110,0.08)',
    barFill: 'rgba(37,99,235,0.72)',
    strokes: ['#2563eb', '#0f766e', '#d97706', '#475569', '#4f46e5', '#15803d', '#0e7490', '#64748b'],
    fills: [
      'rgba(37,99,235,0.76)',
      'rgba(15,118,110,0.74)',
      'rgba(245,158,11,0.72)',
      'rgba(71,85,105,0.68)',
      'rgba(79,70,229,0.68)',
      'rgba(21,128,61,0.68)',
      'rgba(14,116,144,0.68)',
      'rgba(100,116,139,0.64)',
    ],
  };

  function money(v) {
    return '¥' + Number(v).toLocaleString('zh-CN', { minimumFractionDigits: 2 });
  }

  function shortMoney(v) {
    var n = Number(v);
    if (Math.abs(n) >= 10000) return '¥' + (n / 10000).toFixed(1) + '万';
    return '¥' + n.toLocaleString('zh-CN', { minimumFractionDigits: 0 });
  }

  function destroyChart(key) {
    if (chartInstances[key]) {
      chartInstances[key].destroy();
      chartInstances[key] = null;
    }
  }

  function loadSetting(key, defaultVal) {
    try {
      var v = sessionStorage.getItem('sales-report:' + key);
      return v !== null ? JSON.parse(v) : defaultVal;
    } catch (_) {
      return defaultVal;
    }
  }

  function saveSetting(key, val) {
    try {
      sessionStorage.setItem('sales-report:' + key, JSON.stringify(val));
    } catch (_) {}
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

  function resolveCardId(chartKey) {
    var map = {
      trend: 'trend-chart-card',
      compare: 'compare-chart-card',
      categoryPie: 'category-pie-chart-card',
      categoryBar: 'category-bar-chart-card',
      memberLevel: 'member-level-chart-card',
    };
    return map[chartKey] || chartKey;
  }

  function resolveChartKeyFromCardId(cardId) {
    var map = {
      'trend-chart-card': 'trend',
      'compare-chart-card': 'compare',
      'category-pie-chart-card': 'categoryPie',
      'category-bar-chart-card': 'categoryBar',
      'member-level-chart-card': 'memberLevel',
    };
    return map[cardId] || cardId;
  }

  function getCard(chartKey) {
    return document.getElementById(resolveCardId(chartKey));
  }

  function getChartBody(card) {
    return card ? card.querySelector('[data-chart-body]') : null;
  }

  function buildCurrentParams() {
    return new URLSearchParams(window.location.search);
  }

  function fetchJson(url, params) {
    var query = params.toString();
    return fetch(url + (query ? '?' + query : ''), { headers: { Accept: 'application/json' } })
      .then(function (response) {
        if (!response.ok) throw new Error('chart fetch failed');
        return response.json();
      });
  }

  function setCardLoading(card, isLoading) {
    if (!card) return;
    card.classList.toggle('chart-card--loading', isLoading);
  }

  function showChartError(card) {
    if (!card) return;
    var body = getChartBody(card);
    if (!body) return;
    var existing = body.querySelector('[data-chart-error]');
    if (!existing) {
      existing = document.createElement('div');
      existing.className = 'chart-load-error text-danger small text-center mt-2';
      existing.setAttribute('data-chart-error', '');
      body.appendChild(existing);
    }
    existing.textContent = '图表加载失败，请重试。';
  }

  function clearChartError(card) {
    if (!card) return;
    var existing = card.querySelector('[data-chart-error]');
    if (existing) existing.remove();
  }

  function saveChartMetricState(chart) {
    var cardId = resolveCardId(chart);
    var allSettings = loadSettingWithDefaults('settings:' + cardId, {});
    allSettings.metrics = Object.assign({}, metricStates[chart]);
    saveSetting('settings:' + cardId, allSettings);
  }

  function renderTrend(data, options) {
    destroyChart('trend');
    var ctx = document.getElementById('trend-chart');
    if (!ctx) return;
    var trend = data.trend || [];
    var datasets = [];
    if (options.metrics.gross) {
      datasets.push({
        label: '销售总额',
        data: trend.map(function (d) { return Number(d.grossSales); }),
        borderColor: chartPalette.revenue,
        backgroundColor: chartPalette.revenueFill,
        fill: true,
        tension: 0.3,
        pointRadius: isMobile ? 1 : 3,
        pointHoverRadius: 5,
      });
    }
    if (options.metrics.net) {
      datasets.push({
        label: '实收净额',
        data: trend.map(function (d) { return Number(d.netSales); }),
        borderColor: chartPalette.net,
        backgroundColor: chartPalette.netFill,
        fill: true,
        tension: 0.3,
        pointRadius: isMobile ? 1 : 3,
        pointHoverRadius: 5,
      });
    }
    chartInstances.trend = new Chart(ctx, {
      type: 'line',
      data: { labels: trend.map(function (d) { return d.date; }), datasets: datasets },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        interaction: { intersect: false, mode: 'index' },
        plugins: {
          legend: { display: !isMobile, position: 'top' },
          tooltip: { callbacks: { label: function (c) { return c.dataset.label + ': ' + money(c.raw); } } },
        },
        scales: { x: { grid: { display: false } }, y: { ticks: { callback: shortMoney }, beginAtZero: true } },
      },
    });
  }

  function renderCompare(data, options) {
    destroyChart('compare');
    var ctx = document.getElementById('compare-chart');
    var emptyEl = document.getElementById('compare-empty');
    if (!ctx) return;
    var series = data.series || [];
    if (!series.length) {
      if (emptyEl) emptyEl.classList.remove('d-none');
      return;
    }
    if (emptyEl) emptyEl.classList.add('d-none');

    var allDates = [];
    series.forEach(function (s) {
      s.data.forEach(function (d) {
        if (allDates.indexOf(d.date) === -1) allDates.push(d.date);
      });
    });
    allDates.sort();

    var styles = [[], [5, 5], [2, 2]];
    var datasets = [];
    series.forEach(function (s, si) {
      var color = chartPalette.strokes[si % chartPalette.strokes.length];
      var byDate = {};
      s.data.forEach(function (d) { byDate[d.date] = d; });
      if (options.metrics.gross) {
        datasets.push({
          label: s.label + ' · 总额',
          data: allDates.map(function (date) { return byDate[date] ? Number(byDate[date].grossSales) : 0; }),
          borderColor: color,
          borderDash: styles[0],
          tension: 0.3,
          pointRadius: isMobile ? 1 : 2,
          pointHoverRadius: 4,
        });
      }
      if (options.metrics.net) {
        datasets.push({
          label: s.label + ' · 实收',
          data: allDates.map(function (date) { return byDate[date] ? Number(byDate[date].netSales) : 0; }),
          borderColor: color,
          borderDash: styles[1],
          tension: 0.3,
          pointRadius: isMobile ? 1 : 2,
          pointHoverRadius: 4,
        });
      }
      if (options.metrics.count) {
        datasets.push({
          label: s.label + ' · 单数',
          data: allDates.map(function (date) { return byDate[date] ? Number(byDate[date].orderCount) : 0; }),
          borderColor: color,
          borderDash: styles[2],
          tension: 0.3,
          yAxisID: 'yCount',
          pointRadius: isMobile ? 1 : 2,
          pointHoverRadius: 4,
        });
      }
    });

    chartInstances.compare = new Chart(ctx, {
      type: 'line',
      data: { labels: allDates, datasets: datasets },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        interaction: { intersect: false, mode: 'index' },
        plugins: {
          legend: { display: !isMobile, position: 'top' },
          tooltip: {
            callbacks: {
              label: function (c) {
                return c.dataset.label + ': ' + (c.dataset.yAxisID === 'yCount' ? c.raw + ' 单' : money(c.raw));
              },
            },
          },
        },
        scales: {
          x: { grid: { display: false } },
          y: { ticks: { callback: shortMoney }, beginAtZero: true, position: 'left' },
          yCount: {
            display: options.metrics.count,
            position: 'right',
            grid: { drawOnChartArea: false },
            beginAtZero: true,
            ticks: { callback: function (v) { return v + '单'; }, precision: 0 },
          },
        },
      },
    });
  }

  function renderCategoryPie(data, options) {
    destroyChart('categoryPie');
    var ctx = document.getElementById('category-pie-chart');
    if (!ctx) return;
    var cats = (data.category || []).slice();
    var topN = options.topN || 0;
    var slices = cats;
    if (topN > 0 && topN < cats.length) {
      slices = cats.slice(0, topN);
      var otherAmount = cats.slice(topN).reduce(function (s, c) { return s + Number(c.actualAmount); }, 0);
      var otherCount = cats.slice(topN).reduce(function (s, c) { return s + (c.orderCount || 0); }, 0);
      var totalAmount = cats.reduce(function (s, c) { return s + Number(c.actualAmount); }, 0);
      slices.push({
        category: '其他',
        actualAmount: String(otherAmount),
        orderCount: otherCount,
        ratio: totalAmount ? ((otherAmount / totalAmount) * 100).toFixed(1) : '0.0',
      });
    }
    var isAmount = options.displayMode === 'amount';
    chartInstances.categoryPie = new Chart(ctx, {
      type: 'doughnut',
      data: {
        labels: slices.map(function (d) { return d.category; }),
        datasets: [{ data: slices.map(function (d) { return Number(d.actualAmount); }), backgroundColor: chartPalette.fills.slice(0, slices.length), borderColor: '#fff', borderWidth: 2 }],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { display: !isMobile, position: isMobile ? 'bottom' : 'right' },
          tooltip: { callbacks: { label: function (c) { var item = slices[c.dataIndex]; return item.category + ': ' + (isAmount ? money(c.raw) : item.ratio + '%'); } } },
        },
      },
    });
  }

  function renderCategoryBar(data, options) {
    destroyChart('categoryBar');
    var ctx = document.getElementById('category-bar-chart');
    if (!ctx) return;
    var cats = (data.category || []).slice();
    var sortKey = options.sortBy === 'orderCount' ? 'orderCount' : 'actualAmount';
    cats.sort(function (a, b) { return Number(b[sortKey]) - Number(a[sortKey]); });
    var topN = options.topN != null ? options.topN : 10;
    var display = cats.slice(0, topN);
    var isCount = sortKey === 'orderCount';
    chartInstances.categoryBar = new Chart(ctx, {
      type: 'bar',
      data: {
        labels: display.map(function (d) { return d.category; }),
        datasets: [{ label: isCount ? '订单数' : '实收金额', data: display.map(function (d) { return Number(d[sortKey]); }), backgroundColor: chartPalette.barFill, borderColor: chartPalette.revenue, borderWidth: 1 }],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        indexAxis: 'y',
        plugins: { legend: { display: false }, tooltip: { callbacks: { label: function (c) { return isCount ? c.raw + ' 单' : money(c.raw); } } } },
        scales: { x: { ticks: { callback: isCount ? function (v) { return v + '单'; } : shortMoney }, beginAtZero: true }, y: { grid: { display: false } } },
      },
    });
  }

  function renderMemberLevel(data, options) {
    destroyChart('memberLevel');
    var ctx = document.getElementById('member-level-chart');
    if (!ctx) return;
    var levels = data.memberLevel || [];
    var slices = levels.slice();
    if (options.displayMode === 'allMembers') {
      var memberTotal = levels.filter(function (l) { return l.level !== '散客'; }).reduce(function (s, l) { return s + Number(l.amount); }, 0);
      var nonMember = levels.filter(function (l) { return l.level === '散客'; }).reduce(function (s, l) { return s + Number(l.amount); }, 0);
      var tot = memberTotal + nonMember;
      slices = [
        { level: '会员', amount: String(memberTotal), ratio: tot ? ((memberTotal / tot) * 100).toFixed(1) : '0.0' },
        { level: '散客', amount: String(nonMember), ratio: tot ? ((nonMember / tot) * 100).toFixed(1) : '0.0' },
      ];
    }
    chartInstances.memberLevel = new Chart(ctx, {
      type: 'doughnut',
      data: {
        labels: slices.map(function (d) { return d.level; }),
        datasets: [{ data: slices.map(function (d) { return Number(d.amount); }), backgroundColor: chartPalette.fills.slice(0, slices.length), borderColor: '#fff', borderWidth: 2 }],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { display: !isMobile, position: isMobile ? 'bottom' : 'right' },
          tooltip: {
            callbacks: {
              label: function (c) {
                var item = slices[c.dataIndex];
                var vm = options.valueMode || 'both';
                if (vm === 'amount') return item.level + ': ' + money(c.raw);
                if (vm === 'ratio') return item.level + ': ' + item.ratio + '%';
                return item.level + ': ' + money(c.raw) + ' (' + item.ratio + '%)';
              },
            },
          },
        },
      },
    });
  }

  function renderCachedChart(chartKey) {
    if (chartKey === 'trend' && chartDataCache.trend) {
      renderTrend(chartDataCache.trend, loadSettingWithDefaults('settings:trend-chart-card', { granularity: 'day', metrics: metricStates.trend }));
    } else if (chartKey === 'compare' && compareCache) {
      renderCompare(compareCache, { metrics: Object.assign({}, metricStates.compare) });
    } else if (chartKey === 'categoryPie' && chartDataCache.categoryPie) {
      renderCategoryPie(chartDataCache.categoryPie, loadSettingWithDefaults('settings:category-pie-chart-card', { displayMode: 'ratio', topN: 0 }));
    } else if (chartKey === 'categoryBar' && chartDataCache.categoryBar) {
      renderCategoryBar(chartDataCache.categoryBar, loadSettingWithDefaults('settings:category-bar-chart-card', { topN: 10, sortBy: 'amount' }));
    } else if (chartKey === 'memberLevel' && chartDataCache.memberLevel) {
      renderMemberLevel(chartDataCache.memberLevel, loadSettingWithDefaults('settings:member-level-chart-card', { displayMode: 'byLevel', valueMode: 'both' }));
    }
  }

  function loadChart(chartKey, force) {
    var card = getCard(chartKey);
    if (!card) return Promise.resolve();
    if (chartKey === 'compare') {
      if (!compareTags.length) {
        var empty = document.getElementById('compare-empty');
        if (empty) empty.classList.remove('d-none');
        card.setAttribute('data-chart-loaded', 'true');
        return Promise.resolve();
      }
      if (!force && compareCache && card.getAttribute('data-chart-loaded') === 'true') {
        renderCompare(compareCache, { metrics: Object.assign({}, metricStates.compare) });
        return Promise.resolve();
      }
      return fetchCompare();
    }
    if (!force && card.getAttribute('data-chart-loaded') === 'true') {
      renderCachedChart(chartKey);
      return Promise.resolve();
    }

    var endpoint = card.getAttribute('data-chart-endpoint');
    if (!endpoint) return Promise.resolve();
    var params = buildCurrentParams();
    if (chartKey === 'trend') {
      var trendOpts = loadSettingWithDefaults('settings:trend-chart-card', { granularity: 'day', metrics: metricStates.trend });
      params.set('granularity', trendOpts.granularity || 'day');
    }

    setCardLoading(card, true);
    clearChartError(card);
    return fetchJson(endpoint, params)
      .then(function (data) {
        chartDataCache[chartKey] = data;
        card.setAttribute('data-chart-loaded', 'true');
        renderCachedChart(chartKey);
      })
      .catch(function () {
        showChartError(card);
      })
      .finally(function () {
        setCardLoading(card, false);
      });
  }

  function fetchTrend(granularity) {
    var card = getCard('trend');
    if (!card || getChartBody(card).hidden) return;
    var params = buildCurrentParams();
    params.set('granularity', granularity);
    setCardLoading(card, true);
    fetchJson(card.getAttribute('data-chart-endpoint'), params)
      .then(function (data) {
        chartDataCache.trend = data;
        card.setAttribute('data-chart-loaded', 'true');
        renderCachedChart('trend');
      })
      .catch(function () { showChartError(card); })
      .finally(function () { setCardLoading(card, false); });
  }

  function fetchCompare(granularity) {
    var card = getCard('compare');
    if (!card) return Promise.resolve();
    if (!compareTags.length) {
      destroyChart('compare');
      var empty = document.getElementById('compare-empty');
      if (empty) empty.classList.remove('d-none');
      compareCache = null;
      return Promise.resolve();
    }
    var g = granularity || loadSettingWithDefaults('settings:compare-chart-card', { granularity: 'day' }).granularity || 'day';
    var params = buildCurrentParams();
    params.set('granularity', g);
    params.delete('items');
    compareTags.forEach(function (t) { params.append('items', (t.type === 'product' ? 'p:' : 'b:') + t.id); });

    setCardLoading(card, true);
    clearChartError(card);
    return fetchJson(card.getAttribute('data-chart-endpoint'), params)
      .then(function (data) {
        data._granularity = g;
        compareCache = data;
        card.setAttribute('data-chart-loaded', 'true');
        renderCompare(data, { metrics: Object.assign({}, metricStates.compare), granularity: g });
      })
      .catch(function () { showChartError(card); })
      .finally(function () { setCardLoading(card, false); });
  }

  window.SalesReportCharts = {
    renderTrend: renderTrend,
    renderCompare: renderCompare,
    renderCategoryPie: renderCategoryPie,
    renderCategoryBar: renderCategoryBar,
    renderMemberLevel: renderMemberLevel,
    downloadChart: function (canvasId, filename) {
      var canvas = document.getElementById(canvasId);
      if (!canvas) return;
      var now = new Date();
      var ts = now.getFullYear() + String(now.getMonth() + 1).padStart(2, '0') + String(now.getDate()).padStart(2, '0') + '_' + String(now.getHours()).padStart(2, '0') + String(now.getMinutes()).padStart(2, '0') + String(now.getSeconds()).padStart(2, '0');
      var link = document.createElement('a');
      link.download = filename + '_' + ts + '.png';
      link.href = canvas.toDataURL('image/png');
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);
    },
  };

  function restoreCompareTags() {
    var container = document.getElementById('compare-tags');
    if (!container) return;
    container.innerHTML = '';
    compareTags.forEach(function (tag, idx) {
      var badge = document.createElement('span');
      badge.className = 'badge bg-primary me-1 mb-1 compare-tag';
      badge.style.cursor = 'pointer';
      badge.innerHTML = tag.label + ' &times;';
      badge.addEventListener('click', function () { removeCompareTag(idx); });
      container.appendChild(badge);
    });
  }

  function addCompareTag(type, id, label) {
    if (compareTags.some(function (t) { return t.type === type && t.id === id; })) return;
    compareTags.push({ type: type, id: id, label: label });
    saveSetting('compare-tags', compareTags);
    restoreCompareTags();
    var card = getCard('compare');
    if (card && !getChartBody(card).hidden) fetchCompare();
  }

  function removeCompareTag(idx) {
    compareTags.splice(idx, 1);
    saveSetting('compare-tags', compareTags);
    restoreCompareTags();
    var card = getCard('compare');
    if (card && !getChartBody(card).hidden) {
      if (compareTags.length) fetchCompare();
      else {
        destroyChart('compare');
        var empty = document.getElementById('compare-empty');
        if (empty) empty.classList.remove('d-none');
        compareCache = null;
      }
    }
  }

  function syncSettingsUI() {
    document.querySelectorAll('[data-chart-card]').forEach(function (card) {
      var cardId = card.id;
      var settings = loadSettingWithDefaults('settings:' + cardId, {});
      card.querySelectorAll('[data-chart-setting]').forEach(function (el) {
        var key = el.getAttribute('data-key');
        if (settings[key] !== undefined) el.value = settings[key];
      });
      card.querySelectorAll('.chart-metric-toggle').forEach(function (cb) {
        var chartKey = cb.getAttribute('data-chart');
        var metric = cb.getAttribute('data-metric');
        if (metricStates[chartKey] && metricStates[chartKey][metric] !== undefined) {
          cb.checked = metricStates[chartKey][metric];
        }
      });
    });
  }

  function restoreVisibility() {
    document.querySelectorAll('.chart-eye-btn').forEach(function (btn) {
      var cardId = btn.getAttribute('data-chart-vis');
      var card = document.getElementById(cardId);
      var body = getChartBody(card);
      if (!card || !body) return;
      var vis = loadSetting('vis:' + cardId, false);
      body.hidden = !vis;
      card.classList.toggle('chart-card--collapsed', !vis);
      if (vis) loadChart(resolveChartKeyFromCardId(cardId));
    });
  }

  document.addEventListener('click', function (e) {
    var btn = e.target.closest('.chart-eye-btn');
    if (!btn) return;
    var cardId = btn.getAttribute('data-chart-vis');
    var card = document.getElementById(cardId);
    var body = getChartBody(card);
    if (!card || !body) return;
    var willShow = body.hidden;
    body.hidden = !willShow;
    card.classList.toggle('chart-card--collapsed', !willShow);
    saveSetting('vis:' + cardId, willShow);
    if (willShow) loadChart(resolveChartKeyFromCardId(cardId));
  });

  document.addEventListener('change', function (e) {
    var el = e.target;
    if (el.classList.contains('chart-metric-toggle')) {
      var chart = el.getAttribute('data-chart');
      var metric = el.getAttribute('data-metric');
      if (!metricStates[chart]) metricStates[chart] = {};
      metricStates[chart][metric] = el.checked;
      saveChartMetricState(chart);
      if (chart === 'trend') renderCachedChart('trend');
      if (chart === 'compare' && compareCache) renderCompare(compareCache, { metrics: metricStates.compare });
    }

    if (el.hasAttribute('data-chart-setting')) {
      var chartKey = el.getAttribute('data-chart-setting');
      var key = el.getAttribute('data-key');
      var val = el.type === 'number' ? parseInt(el.value, 10) : el.value;
      if (el.type === 'number' && (isNaN(val) || val < 0)) val = 0;
      var cardId = resolveCardId(chartKey);
      var allSettings = loadSettingWithDefaults('settings:' + cardId, {});
      allSettings[key] = val;
      saveSetting('settings:' + cardId, allSettings);

      if (chartKey === 'trend') {
        if (key === 'granularity') fetchTrend(val);
        else renderCachedChart('trend');
      } else if (chartKey === 'compare') {
        if (key === 'granularity') fetchCompare(val);
      } else {
        renderCachedChart(chartKey);
      }
    }
  });

  document.addEventListener('input', function (e) {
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
      window.clearTimeout(lookupTimer);
      lookupTimer = window.setTimeout(function () { renderCachedChart(chartKey); }, 120);
      return;
    }

    if (el.id !== 'compare-search') return;
    window.clearTimeout(lookupTimer);
    lookupTimer = window.setTimeout(function () {
      var q = (el.value || '').trim();
      var dropdown = document.getElementById('compare-search-dropdown');
      var endpoint = el.getAttribute('data-lookup-endpoint');
      if (!dropdown || !endpoint) return;
      if (!q) {
        dropdown.classList.add('d-none');
        dropdown.innerHTML = '';
        return;
      }
      var params = buildCurrentParams();
      params.set('q', q);
      fetchJson(endpoint, params)
        .then(function (payload) {
          var results = payload.results || [];
          dropdown.innerHTML = '';
          results.slice(0, 10).forEach(function (result) {
            var li = document.createElement('li');
            li.className = 'list-group-item list-group-item-action py-1 small';
            li.style.cursor = 'pointer';
            li.textContent = result.label;
            li.addEventListener('click', function () {
              addCompareTag(result.type, result.id, result.label);
              dropdown.classList.add('d-none');
              el.value = '';
            });
            dropdown.appendChild(li);
          });
          dropdown.classList.toggle('d-none', results.length === 0);
        })
        .catch(function () {
          dropdown.classList.add('d-none');
        });
    }, 180);
  });

  document.addEventListener('click', function (e) {
    var dropdown = document.getElementById('compare-search-dropdown');
    if (!dropdown) return;
    if (!e.target.closest('#compare-search') && !e.target.closest('#compare-search-dropdown')) {
      dropdown.classList.add('d-none');
    }
  });

  function init() {
    if (!window.Chart) return;
    Chart.defaults.font.family = 'inherit';
    Chart.defaults.font.size = isMobile ? 11 : 12;
    Chart.defaults.color = '#6c757d';

    var trendCardSettings = loadSettingWithDefaults('settings:trend-chart-card', { metrics: metricStates.trend });
    if (trendCardSettings.metrics) metricStates.trend = Object.assign(metricStates.trend, trendCardSettings.metrics);
    var compareCardSettings = loadSettingWithDefaults('settings:compare-chart-card', { metrics: metricStates.compare });
    if (compareCardSettings.metrics) metricStates.compare = Object.assign(metricStates.compare, compareCardSettings.metrics);

    compareTags = loadSetting('compare-tags', []);
    restoreCompareTags();
    syncSettingsUI();
    restoreVisibility();
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();
