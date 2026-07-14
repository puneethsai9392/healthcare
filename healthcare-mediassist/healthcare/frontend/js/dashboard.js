/* ================================================================
   MediAssist AI — Analytics Dashboard Controller
   ================================================================ */

class DashboardController {
  /**
   * @param {App} app - Main application instance
   */
  constructor(app) {
    this.app = app;
    this.refreshInterval = null;
    this.isVisible = false;
    this.lastData = null;
  }

  /**
   * Initialize dashboard controller
   */
  init() {
    this.setupEventListeners();
  }

  /**
   * Set up event listeners
   */
  setupEventListeners() {
    const btnRefresh = document.getElementById('btn-refresh-dashboard');
    if (btnRefresh) {
      btnRefresh.addEventListener('click', () => this.loadAnalytics());
    }

    const timeRange = document.getElementById('time-range-select');
    if (timeRange) {
      timeRange.addEventListener('change', () => this.loadAnalytics());
    }
  }

  /**
   * Called when the dashboard view becomes active
   */
  onViewActivated() {
    this.isVisible = true;
    this.loadAnalytics();
    this.startAutoRefresh();
  }

  /**
   * Called when navigating away from dashboard
   */
  onViewDeactivated() {
    this.isVisible = false;
    this.stopAutoRefresh();
  }

  /**
   * Start auto-refresh every 30 seconds
   */
  startAutoRefresh() {
    this.stopAutoRefresh();
    this.refreshInterval = setInterval(() => {
      if (this.isVisible) {
        this.loadAnalytics(true);
      }
    }, 30000);
  }

  /**
   * Stop auto-refresh
   */
  stopAutoRefresh() {
    if (this.refreshInterval) {
      clearInterval(this.refreshInterval);
      this.refreshInterval = null;
    }
  }

  /**
   * Load analytics data from the API
   * @param {boolean} silent - If true, don't show errors
   */
  async loadAnalytics(silent = false) {
    try {
      const data = await this.app.apiRequest('/analytics/summary');
      this.lastData = data;
      this.updateStatCards(data);
      this.renderIntentChart(data);
      this.renderTopEntities(data);
      this.renderRecentActivity(data);
    } catch (error) {
      if (!silent) {
        // Show empty state gracefully
        this.showEmptyState();
      }
    }
  }

  /**
   * Update the 4 stat cards with animated counters
   * @param {object} data - Analytics summary data
   */
  updateStatCards(data) {
    // Total Queries
    const totalQueriesEl = document.querySelector('#stat-total-queries .stat-value');
    if (totalQueriesEl) {
      const target = data.total_queries || data.totalQueries || 0;
      this.app.animateCounter(totalQueriesEl, target);
    }

    // Avg Confidence (circular progress)
    const avgConfidence = data.avg_confidence || data.avgConfidence || 0;
    this.createCircularProgress(Math.round(avgConfidence * 100));

    // Entities Extracted
    const entitiesEl = document.querySelector('#stat-entities-extracted .stat-value');
    if (entitiesEl) {
      const target = data.total_entities || data.totalEntities || 0;
      this.app.animateCounter(entitiesEl, target);
    }

    // Active Categories
    const categoriesEl = document.querySelector('#stat-active-categories .stat-value');
    if (categoriesEl) {
      const target = data.active_categories || data.activeCategories || 0;
      this.app.animateCounter(categoriesEl, target);
    }
  }

  /**
   * Create an SVG circular progress indicator
   * @param {number} percentage - 0–100
   */
  createCircularProgress(percentage) {
    const wrapper = document.getElementById('confidence-progress');
    if (!wrapper) return;

    const radius = 20;
    const circumference = 2 * Math.PI * radius;
    const offset = circumference - (percentage / 100) * circumference;

    wrapper.innerHTML = `
      <svg width="52" height="52" viewBox="0 0 52 52">
        <defs>
          <linearGradient id="progressGradient" x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" style="stop-color: var(--color-teal)" />
            <stop offset="100%" style="stop-color: var(--color-purple)" />
          </linearGradient>
        </defs>
        <circle class="circular-progress-bg" cx="26" cy="26" r="${radius}" />
        <circle
          class="circular-progress-fill"
          cx="26" cy="26" r="${radius}"
          stroke-dasharray="${circumference}"
          stroke-dashoffset="${offset}"
        />
        <text class="circular-progress-text" x="26" y="28" transform="rotate(90 26 26)">${percentage}%</text>
      </svg>
    `;
  }

  /**
   * Render horizontal bar chart for intent distribution
   * @param {object} data - Analytics data
   */
  renderIntentChart(data) {
    const container = document.getElementById('intent-chart');
    if (!container) return;

    const intents = data.intent_distribution || data.intentDistribution || {};
    const entries = Object.entries(intents);

    if (entries.length === 0) {
      container.innerHTML = '<p class="empty-state-text">No data yet. Start chatting to see intent distribution.</p>';
      return;
    }

    const maxVal = Math.max(...entries.map(([, v]) => v), 1);

    // Color gradient variants for bars
    const barColors = [
      'linear-gradient(90deg, #00d4aa, #00b894)',
      'linear-gradient(90deg, #7c3aed, #6d28d9)',
      'linear-gradient(90deg, #3b82f6, #2563eb)',
      'linear-gradient(90deg, #f59e0b, #d97706)',
      'linear-gradient(90deg, #10b981, #059669)',
      'linear-gradient(90deg, #ef4444, #dc2626)',
    ];

    let html = '';
    entries
      .sort((a, b) => b[1] - a[1])
      .forEach(([intent, count], i) => {
        const pct = Math.round((count / maxVal) * 100);
        const color = barColors[i % barColors.length];
        const displayName = intent.replace(/_/g, ' ').replace(/\b\w/g, c => c.toUpperCase());

        html += `
          <div class="intent-bar-row" style="animation-delay: ${i * 80}ms">
            <span class="intent-bar-label">${displayName}</span>
            <div class="intent-bar-track">
              <div class="intent-bar-fill" style="width: ${pct}%; background: ${color};"></div>
            </div>
            <span class="intent-bar-value">${count}</span>
          </div>
        `;
      });

    container.innerHTML = html;

    // Animate bars in (set width after render)
    requestAnimationFrame(() => {
      container.querySelectorAll('.intent-bar-fill').forEach(bar => {
        const targetWidth = bar.style.width;
        bar.style.width = '0%';
        requestAnimationFrame(() => {
          bar.style.width = targetWidth;
        });
      });
    });
  }

  /**
   * Render top entities list
   * @param {object} data - Analytics data
   */
  renderTopEntities(data) {
    const container = document.getElementById('top-entities');
    if (!container) return;

    const entities = data.top_entities || data.topEntities || [];

    if (entities.length === 0) {
      container.innerHTML = '<p class="empty-state-text">No entities extracted yet.</p>';
      return;
    }

    let html = '';
    entities.slice(0, 10).forEach((entity, i) => {
      const name = entity.value || entity.text || entity.name || 'Unknown';
      const count = entity.count || entity.frequency || 1;
      const type = (entity.type || entity.entity_type || '').toLowerCase();

      const typeColorMap = {
        symptom: 'var(--color-amber)',
        medication: 'var(--color-teal)',
        diagnosis: 'var(--color-purple)',
        body_part: 'var(--color-blue)',
        dosage: 'var(--color-green)'
      };
      const dotColor = typeColorMap[type] || 'var(--color-teal)';

      html += `
        <div class="top-entity-item" style="animation-delay: ${i * 60}ms">
          <span class="top-entity-rank" style="background: ${dotColor}20; color: ${dotColor}">${i + 1}</span>
          <span class="top-entity-name">${this.escapeHTML(name)}</span>
          ${type ? `<span class="entity-pill ${type}" style="font-size:0.65rem;padding:2px 8px;">${type.replace(/_/g, ' ')}</span>` : ''}
          <span class="top-entity-count" style="color: ${dotColor}">×${count}</span>
        </div>
      `;
    });

    container.innerHTML = html;
  }

  /**
   * Render recent activity timeline
   * @param {object} data - Analytics data
   */
  renderRecentActivity(data) {
    const container = document.getElementById('recent-activity');
    if (!container) return;

    const activities = data.recent_activity || data.recentActivity || data.recent_queries || [];

    if (activities.length === 0) {
      this.showEmptyState();
      return;
    }

    // Hide empty state
    const emptyState = document.getElementById('dashboard-empty-state');
    if (emptyState) emptyState.style.display = 'none';

    const dotColors = [
      'var(--color-teal)',
      'var(--color-purple)',
      'var(--color-blue)',
      'var(--color-amber)',
      'var(--color-green)',
    ];

    let html = '';
    activities.slice(0, 15).forEach((activity, i) => {
      const text = activity.message || activity.query || activity.text || 'Query';
      const time = activity.timestamp || activity.time || activity.created_at || '';
      const intent = activity.intent || '';
      const color = dotColors[i % dotColors.length];

      html += `
        <div class="activity-item" style="animation-delay: ${i * 50}ms">
          <span class="activity-dot" style="background: ${color}"></span>
          <div class="activity-info">
            <div class="activity-text">${this.escapeHTML(this.truncate(text, 100))}</div>
            ${intent ? `<span class="entity-pill" style="margin-top:4px;font-size:0.65rem;padding:2px 8px;background:var(--color-purple-dim);color:var(--color-purple);border:1px solid rgba(124,58,237,0.25);">${intent}</span>` : ''}
            <div class="activity-time">${time ? this.app.formatTimestamp(time) : ''}</div>
          </div>
        </div>
      `;
    });

    container.innerHTML = html;
  }

  /**
   * Show empty state for the dashboard
   */
  showEmptyState() {
    // Reset stat values to 0
    document.querySelectorAll('.stat-value').forEach(el => {
      el.textContent = '0';
    });

    this.createCircularProgress(0);

    const intentChart = document.getElementById('intent-chart');
    if (intentChart) {
      intentChart.innerHTML = '<p class="empty-state-text">No data yet. Start chatting to see intent distribution.</p>';
    }

    const topEntities = document.getElementById('top-entities');
    if (topEntities) {
      topEntities.innerHTML = '<p class="empty-state-text">No entities extracted yet.</p>';
    }

    const recentActivity = document.getElementById('recent-activity');
    if (recentActivity) {
      recentActivity.innerHTML = `
        <div class="empty-state" id="dashboard-empty-state">
          <svg width="64" height="64" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1" stroke-linecap="round" stroke-linejoin="round" opacity="0.3">
            <path d="M21 15a2 2 0 01-2 2H7l-4 4V5a2 2 0 012-2h14a2 2 0 012 2z"/>
          </svg>
          <h3>No Activity Yet</h3>
          <p>Start chatting with MediAssist AI to see your activity and analytics here.</p>
        </div>
      `;
    }
  }

  /**
   * Truncate text with ellipsis
   * @param {string} text
   * @param {number} maxLen
   * @returns {string}
   */
  truncate(text, maxLen) {
    if (text.length <= maxLen) return text;
    return text.substring(0, maxLen) + '…';
  }

  /**
   * Escape HTML
   * @param {string} str
   * @returns {string}
   */
  escapeHTML(str) {
    const div = document.createElement('div');
    div.textContent = str;
    return div.innerHTML;
  }
}
