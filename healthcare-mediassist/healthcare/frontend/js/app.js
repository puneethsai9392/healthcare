/* ================================================================
   MediAssist AI — Main Application Controller
   ================================================================ */

const API_BASE = 'http://localhost:5000/api';

class App {
  constructor() {
    this.currentView = 'chat';
    this.sidebarCollapsed = false;
    this.controllers = {};
  }

  /**
   * Initialize the application
   */
  init() {
    this.cacheDOMElements();
    this.setupNavigation();
    this.setupSidebarToggle();
    this.setupKeyboardShortcuts();
    this.navigate('chat');

    // Initialize sub-controllers after a tick so DOM is ready
    requestAnimationFrame(() => {
      if (typeof ChatController !== 'undefined') {
        this.controllers.chat = new ChatController(this);
        this.controllers.chat.init();
      }
      if (typeof RecordsController !== 'undefined') {
        this.controllers.records = new RecordsController(this);
        this.controllers.records.init();
      }
      if (typeof DashboardController !== 'undefined') {
        this.controllers.dashboard = new DashboardController(this);
        this.controllers.dashboard.init();
      }
    });
  }

  /**
   * Cache frequently used DOM elements
   */
  cacheDOMElements() {
    this.sidebar = document.getElementById('sidebar');
    this.sidebarToggle = document.getElementById('sidebar-toggle');
    this.navItems = document.querySelectorAll('.nav-item');
    this.views = document.querySelectorAll('.view');
    this.toastContainer = document.getElementById('toast-container');
  }

  /**
   * Set up navigation click handlers
   */
  setupNavigation() {
    this.navItems.forEach(item => {
      item.addEventListener('click', () => {
        const view = item.dataset.view;
        if (view) this.navigate(view);
      });
    });
  }

  /**
   * Set up sidebar collapse/expand toggle
   */
  setupSidebarToggle() {
    this.sidebarToggle.addEventListener('click', () => {
      this.sidebarCollapsed = !this.sidebarCollapsed;
      this.sidebar.classList.toggle('collapsed', this.sidebarCollapsed);
    });
  }

  /**
   * Set up keyboard shortcuts (Ctrl+1/2/3 for view switching)
   */
  setupKeyboardShortcuts() {
    document.addEventListener('keydown', (e) => {
      if (e.ctrlKey || e.metaKey) {
        switch (e.key) {
          case '1':
            e.preventDefault();
            this.navigate('chat');
            break;
          case '2':
            e.preventDefault();
            this.navigate('records');
            break;
          case '3':
            e.preventDefault();
            this.navigate('dashboard');
            break;
        }
      }
    });
  }

  /**
   * Navigate between views with transition
   * @param {string} view - 'chat' | 'records' | 'dashboard'
   */
  navigate(view) {
    if (this.currentView === view) return;
    this.currentView = view;

    // Update nav items
    this.navItems.forEach(item => {
      item.classList.toggle('active', item.dataset.view === view);
    });

    // Switch views
    this.views.forEach(v => {
      v.classList.remove('active');
    });

    const targetView = document.getElementById(`${view}-view`);
    if (targetView) {
      targetView.classList.add('active');
    }

    // Notify controller that its view is now active
    if (view === 'dashboard' && this.controllers.dashboard) {
      this.controllers.dashboard.onViewActivated();
    }
  }

  /**
   * Show a toast notification
   * @param {string} message - Notification text
   * @param {'success'|'error'|'info'|'warning'} type - Toast type
   * @param {number} duration - Auto-dismiss in ms (default 4000)
   */
  showToast(message, type = 'info', duration = 4000) {
    const iconMap = {
      success: '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M22 11.08V12a10 10 0 11-5.93-9.14"/><polyline points="22 4 12 14.01 9 11.01"/></svg>',
      error: '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"/><line x1="15" y1="9" x2="9" y2="15"/><line x1="9" y1="9" x2="15" y2="15"/></svg>',
      info: '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"/><line x1="12" y1="16" x2="12" y2="12"/><line x1="12" y1="8" x2="12.01" y2="8"/></svg>',
      warning: '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M10.29 3.86L1.82 18a2 2 0 001.71 3h16.94a2 2 0 001.71-3L13.71 3.86a2 2 0 00-3.42 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>'
    };

    const toast = document.createElement('div');
    toast.className = `toast ${type}`;
    toast.innerHTML = `
      <span class="toast-icon">${iconMap[type] || iconMap.info}</span>
      <span>${message}</span>
    `;

    this.toastContainer.appendChild(toast);

    // Auto-remove
    setTimeout(() => {
      toast.classList.add('removing');
      toast.addEventListener('animationend', () => toast.remove());
    }, duration);
  }

  /**
   * Format a timestamp for display
   * @param {Date|string} date
   * @returns {string}
   */
  formatTimestamp(date) {
    const d = date instanceof Date ? date : new Date(date);
    const now = new Date();
    const diffMs = now - d;
    const diffMins = Math.floor(diffMs / 60000);

    if (diffMins < 1) return 'Just now';
    if (diffMins < 60) return `${diffMins}m ago`;
    if (diffMins < 1440) return `${Math.floor(diffMins / 60)}h ago`;
    return d.toLocaleDateString('en-US', { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' });
  }

  /**
   * Animate a numeric counter from current value to target
   * @param {HTMLElement} element - Element displaying the number
   * @param {number} target - Target value
   * @param {number} duration - Animation duration in ms
   */
  animateCounter(element, target, duration = 1000) {
    const start = parseInt(element.textContent) || 0;
    const range = target - start;
    if (range === 0) return;

    const startTime = performance.now();

    const step = (timestamp) => {
      const elapsed = timestamp - startTime;
      const progress = Math.min(elapsed / duration, 1);
      // Ease out cubic
      const eased = 1 - Math.pow(1 - progress, 3);
      const current = Math.round(start + range * eased);
      element.textContent = current.toLocaleString();

      if (progress < 1) {
        requestAnimationFrame(step);
      }
    };

    requestAnimationFrame(step);
  }

  /**
   * Set loading state on an element
   * @param {HTMLElement} element
   * @param {boolean} loading
   */
  setLoading(element, loading) {
    if (loading) {
      element.dataset.originalContent = element.innerHTML;
      element.innerHTML = `
        <div class="skeleton skeleton-line" style="width: 90%"></div>
        <div class="skeleton skeleton-line" style="width: 70%"></div>
        <div class="skeleton skeleton-line" style="width: 50%"></div>
      `;
    } else if (element.dataset.originalContent) {
      element.innerHTML = element.dataset.originalContent;
      delete element.dataset.originalContent;
    }
  }

  /**
   * Make an API request with error handling
   * @param {string} endpoint - API endpoint (e.g. '/chat')
   * @param {string} method - HTTP method
   * @param {object} body - Request body (for POST/PUT)
   * @returns {Promise<object>} - Parsed JSON response
   */
  async apiRequest(endpoint, method = 'GET', body = null) {
    const url = `${API_BASE}${endpoint}`;
    const options = {
      method,
      headers: { 'Content-Type': 'application/json' }
    };

    if (body && method !== 'GET') {
      options.body = JSON.stringify(body);
    }

    try {
      const response = await fetch(url, options);

      if (!response.ok) {
        const errorData = await response.json().catch(() => ({}));
        throw new Error(errorData.error || `Request failed (${response.status})`);
      }

      return await response.json();
    } catch (error) {
      if (error.name === 'TypeError' && error.message.includes('fetch')) {
        throw new Error('Cannot connect to server. Please ensure the backend is running.');
      }
      throw error;
    }
  }
}

// ── Initialize on DOM ready ──
const app = new App();
document.addEventListener('DOMContentLoaded', () => app.init());
