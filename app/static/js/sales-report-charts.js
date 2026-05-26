(function () {
  'use strict';

  // ---- Read chart data from SSR-embedded JSON ---------------------------------
  var dataEl = document.getElementById('chart-data');
  if (!dataEl) return;
  var chartData;
  try {
    chartData = JSON.parse(dataEl.textContent);
  } catch (_) {
    return;
  }

  var isMobile = window.matchMedia('(max-width: 767.98px)').matches;

  // ---- Shared Chart.js defaults -------------------------------------------------
  Chart.defaults.font.family = 'inherit';
  Chart.defaults.font.size = isMobile ? 11 : 12;
  Chart.defaults.color = '#6c757d';

  function money(v) {
    return '¥' + Number(v).toLocaleString('zh-CN', { minimumFractionDigits: 2 });
  }

  function shortMoney(v) {
    var n = Number(v);
    if (Math.abs(n) >= 10000) return '¥' + (n / 10000).toFixed(1) + '万';
    return '¥' + n.toLocaleString('zh-CN', { minimumFractionDigits: 0 });
  }

  // ---- 1. Trend Line Chart ------------------------------------------------------
  (function () {
    var ctx = document.getElementById('trend-chart');
    if (!ctx) return;
    var trend = chartData.trend || [];
    new Chart(ctx, {
      type: 'line',
      data: {
        labels: trend.map(function (d) { return d.date; }),
        datasets: [
          {
            label: '销售总额',
            data: trend.map(function (d) { return Number(d.grossSales); }),
            borderColor: '#0d6efd',
            backgroundColor: 'rgba(13, 110, 253, 0.08)',
            fill: true,
            tension: 0.3,
            pointRadius: isMobile ? 1 : 3,
            pointHoverRadius: 5,
          },
          {
            label: '实收净额',
            data: trend.map(function (d) { return Number(d.netSales); }),
            borderColor: '#198754',
            backgroundColor: 'rgba(25, 135, 84, 0.06)',
            fill: true,
            tension: 0.3,
            pointRadius: isMobile ? 1 : 3,
            pointHoverRadius: 5,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        interaction: { intersect: false, mode: 'index' },
        plugins: {
          legend: {
            display: !isMobile,
            position: 'top',
          },
          tooltip: {
            callbacks: {
              label: function (ctx) { return ctx.dataset.label + ': ' + money(ctx.raw); },
            },
          },
        },
        scales: {
          x: { grid: { display: false } },
          y: {
            ticks: { callback: shortMoney },
            beginAtZero: true,
          },
        },
      },
    });
  })();

  // ---- 2. Category Doughnut Chart -----------------------------------------------
  (function () {
    var ctx = document.getElementById('category-pie-chart');
    if (!ctx) return;
    var category = chartData.category || [];
    var colors = ['#0d6efd', '#198754', '#ffc107', '#dc3545', '#6f42c1',
                   '#20c997', '#fd7e14', '#0dcaf0', '#d63384', '#adb5bd'];
    new Chart(ctx, {
      type: 'doughnut',
      data: {
        labels: category.map(function (d) { return d.category; }),
        datasets: [{
          data: category.map(function (d) { return Number(d.actualAmount); }),
          backgroundColor: colors.slice(0, category.length),
          borderWidth: 1,
        }],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: {
            display: !isMobile,
            position: isMobile ? 'bottom' : 'right',
          },
          tooltip: {
            callbacks: {
              label: function (ctx) {
                var item = category[ctx.dataIndex];
                return item.category + ': ' + money(ctx.raw) + ' (' + item.ratio + '%)';
              },
            },
          },
        },
      },
    });
  })();

  // ---- 3. Category Horizontal Bar Chart -----------------------------------------
  (function () {
    var ctx = document.getElementById('category-bar-chart');
    if (!ctx) return;
    var category = chartData.category || [];

    // Top-N slicing: read value from hidden input, default to showing all
    var topNEl = document.getElementById('top-n-value');
    var topN = null;
    if (topNEl) {
      topN = parseInt(topNEl.value, 10) || 10;
    }
    var displayCategories = topN ? category.slice(0, topN) : category;

    new Chart(ctx, {
      type: 'bar',
      data: {
        labels: displayCategories.map(function (d) { return d.category; }),
        datasets: [{
          label: '实收金额',
          data: displayCategories.map(function (d) { return Number(d.actualAmount); }),
          backgroundColor: 'rgba(13, 110, 253, 0.75)',
          borderColor: '#0d6efd',
          borderWidth: 1,
        }],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        indexAxis: 'y',
        plugins: {
          legend: { display: false },
          tooltip: {
            callbacks: { label: function (ctx) { return money(ctx.raw); } },
          },
        },
        scales: {
          x: {
            ticks: { callback: shortMoney },
            beginAtZero: true,
          },
          y: {
            grid: { display: false },
          },
        },
      },
    });
  })();

  // ---- 4. Member Level Doughnut -----------------------------------------------
  (function () {
    var ctx = document.getElementById('member-level-chart');
    if (!ctx) return;
    var levels = chartData.memberLevel || [];
    var colors = ['#198754', '#0d6efd', '#ffc107', '#6f42c1', '#dc3545',
                   '#20c997', '#fd7e14', '#0dcaf0', '#d63384', '#adb5bd'];
    new Chart(ctx, {
      type: 'doughnut',
      data: {
        labels: levels.map(function (d) { return d.level; }),
        datasets: [{
          data: levels.map(function (d) { return Number(d.amount); }),
          backgroundColor: colors.slice(0, levels.length),
          borderWidth: 1,
        }],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: {
            display: !isMobile,
            position: isMobile ? 'bottom' : 'right',
          },
          tooltip: {
            callbacks: {
              label: function (ctx) {
                var item = levels[ctx.dataIndex];
                return item.level + ': ' + money(ctx.raw) + ' (' + item.ratio + '%)';
              },
            },
          },
        },
      },
    });
  })();

  // ---- PNG Download Helper -------------------------------------------------------
  window.downloadChart = function (canvasId, filename) {
    var canvas = document.getElementById(canvasId);
    if (!canvas) return;
    var now = new Date();
    var ts = now.getFullYear()
        + String(now.getMonth() + 1).padStart(2, '0')
        + String(now.getDate()).padStart(2, '0')
        + '_'
        + String(now.getHours()).padStart(2, '0')
        + String(now.getMinutes()).padStart(2, '0')
        + String(now.getSeconds()).padStart(2, '0');
    var link = document.createElement('a');
    link.download = filename + '_' + ts + '.png';
    link.href = canvas.toDataURL('image/png');
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
  };

  // ---- Chart Visibility Toggles ------------------------------------------------
  (function () {
    var toggles = document.querySelectorAll('.chart-toggle');
    var storageKey = 'sales-report-chart-visibility';

    // Load saved state
    var saved;
    try {
      saved = JSON.parse(sessionStorage.getItem(storageKey));
    } catch (_) {
      saved = null;
    }

    toggles.forEach(function (toggle) {
      var cardId = toggle.getAttribute('data-chart');
      var card = document.getElementById(cardId);
      if (!card) return;

      // Apply saved state or default (checked = visible)
      if (saved && saved.hasOwnProperty(cardId)) {
        toggle.checked = saved[cardId];
        card.style.display = saved[cardId] ? '' : 'none';
      }

      toggle.addEventListener('change', function () {
        card.style.display = toggle.checked ? '' : 'none';
        // Save state
        var state = {};
        toggles.forEach(function (t) {
          state[t.getAttribute('data-chart')] = t.checked;
        });
        try {
          sessionStorage.setItem(storageKey, JSON.stringify(state));
        } catch (_) {}
      });
    });
  })();
})();
