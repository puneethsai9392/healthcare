/* ================================================================
   MediAssist AI — Chat Interface Controller
   ================================================================ */

class ChatController {
  /**
   * @param {App} app - Main application instance
   */
  constructor(app) {
    this.app = app;
    this.chatMessages = null;
    this.chatInput = null;
    this.btnSend = null;
    this.isProcessing = false;
  }

  /**
   * Initialize chat controller
   */
  init() {
    this.chatMessages = document.getElementById('chat-messages');
    this.chatInput = document.getElementById('chat-input');
    this.btnSend = document.getElementById('btn-send');
    this.chatContainer = document.getElementById('chat-container');

    this.setupEventListeners();
    this.loadGreeting();
  }

  /**
   * Set up all event listeners
   */
  setupEventListeners() {
    // Send button
    this.btnSend.addEventListener('click', () => this.handleSend());

    // Enter to send, Shift+Enter for newline
    this.chatInput.addEventListener('keydown', (e) => {
      if (e.key === 'Enter' && !e.shiftKey) {
        e.preventDefault();
        this.handleSend();
      }
    });

    // Auto-resize textarea
    this.chatInput.addEventListener('input', () => {
      this.chatInput.style.height = 'auto';
      this.chatInput.style.height = Math.min(this.chatInput.scrollHeight, 120) + 'px';
    });

    // Quick action chips
    const quickActions = document.getElementById('quick-actions');
    if (quickActions) {
      quickActions.addEventListener('click', (e) => {
        const chip = e.target.closest('.chip');
        if (chip) {
          this.handleQuickAction(chip.dataset.action);
        }
      });
    }

    // Clear chat button
    const btnClear = document.getElementById('btn-clear-chat');
    if (btnClear) {
      btnClear.addEventListener('click', () => this.clearHistory());
    }
  }

  /**
   * Load initial greeting message
   */
  loadGreeting() {
    const greetingData = {
      response: "Hello! I'm MediAssist AI, your healthcare assistant. I can help you with symptom analysis, medication information, appointment booking, and more. How can I help you today?",
      intent: { name: 'greeting', confidence: 0.98 },
      entities: [],
      follow_up_suggestions: [
        'I have a headache and fever',
        'Tell me about ibuprofen',
        'I need to book a check-up'
      ]
    };

    this.addMessage(greetingData.response, 'bot', greetingData);
  }

  /**
   * Handle sending a message
   */
  async handleSend() {
    const text = this.chatInput.value.trim();
    if (!text || this.isProcessing) return;

    // Clear input
    this.chatInput.value = '';
    this.chatInput.style.height = 'auto';

    // Show user message immediately
    this.addMessage(text, 'user');

    // Send to API
    await this.sendMessage(text);
  }

  /**
   * Send a message to the chat API
   * @param {string} text
   */
  async sendMessage(text) {
    this.isProcessing = true;
    this.btnSend.disabled = true;

    this.showTypingIndicator();

    try {
      const data = await this.app.apiRequest('/chat', 'POST', { message: text });
      this.hideTypingIndicator();
      this.addMessage(data.response, 'bot', data);
    } catch (error) {
      this.hideTypingIndicator();
      this.app.showToast(error.message || 'Failed to get response', 'error');

      // Show error message in chat
      this.addMessage('Sorry, I encountered an error processing your request. Please try again.', 'bot', {
        intent: { name: 'error', confidence: 0 },
        entities: []
      });
    } finally {
      this.isProcessing = false;
      this.btnSend.disabled = false;
      this.chatInput.focus();
    }
  }

  /**
   * Add a message to the chat DOM
   * @param {string} content - Message text
   * @param {'user'|'bot'} sender
   * @param {object} data - Full response data (for bot messages)
   */
  addMessage(content, sender, data = null) {
    const messageEl = document.createElement('div');
    const isEmergency = data && data.is_emergency;
    messageEl.className = `message ${sender}${isEmergency ? ' emergency' : ''}`;

    const now = new Date();
    const timeStr = now.toLocaleTimeString('en-US', { hour: '2-digit', minute: '2-digit' });

    if (sender === 'user') {
      messageEl.innerHTML = `
        <div class="message-avatar">You</div>
        <div class="message-content">
          <div class="message-header">
            <span class="message-sender">You</span>
            <span class="message-time">${timeStr}</span>
          </div>
          <div class="message-text">${this.escapeHTML(content)}</div>
        </div>
      `;
    } else {
      messageEl.innerHTML = `
        <div class="message-avatar">
          <svg width="18" height="18" viewBox="0 0 32 32" fill="none">
            <rect x="6" y="13" width="20" height="6" rx="2" fill="currentColor"/>
            <rect x="13" y="6" width="6" height="20" rx="2" fill="currentColor"/>
          </svg>
        </div>
        <div class="message-content">
          <div class="message-header">
            <span class="message-sender">MediAssist AI</span>
            <span class="message-time">${timeStr}</span>
          </div>
          ${this.createBotMessage(content, data)}
        </div>
      `;
    }

    this.chatMessages.appendChild(messageEl);
    this.scrollToBottom();

    // Attach follow-up chip listeners
    if (sender === 'bot') {
      messageEl.querySelectorAll('.followup-chip').forEach(chip => {
        chip.addEventListener('click', () => {
          this.chatInput.value = chip.textContent;
          this.handleSend();
        });
      });

      // Disclaimer toggle
      const disclaimer = messageEl.querySelector('.disclaimer');
      if (disclaimer) {
        disclaimer.addEventListener('click', () => {
          disclaimer.classList.toggle('expanded');
        });
      }
    }
  }

  /**
   * Build rich bot message HTML
   * @param {string} text - Response text
   * @param {object} data - Full response data
   * @returns {string} HTML string
   */
  createBotMessage(text, data) {
    let html = `<div class="message-text">${this.escapeHTML(text)}</div>`;

    if (!data) return html;

    // Entity pills
    const entities = data.entities || [];
    if (entities.length > 0) {
      html += '<div class="entity-pills">';
      entities.forEach(entity => {
        const type = (entity.type || entity.entity_type || 'unknown').toLowerCase();
        const value = entity.value || entity.text || entity.word || '';
        html += `<span class="entity-pill ${type}" title="${type.toUpperCase()}">
          <span class="entity-pill-type">${type}</span>
          ${this.escapeHTML(value)}
        </span>`;
      });
      html += '</div>';
    }

    // Intent with confidence bar
    const intent = data.intent;
    if (intent && intent.name) {
      const confidence = Math.round((intent.confidence || 0) * 100);
      html += `
        <div class="intent-section">
          <div class="intent-label">Detected Intent</div>
          <div class="intent-name">${this.formatIntentName(intent.name)}</div>
          <div class="confidence-bar">
            <div class="confidence-fill" style="width: ${confidence}%"></div>
          </div>
          <div style="font-size: 0.72rem; color: var(--color-text-muted); margin-top: 4px;">${confidence}% confidence</div>
        </div>
      `;
    }

    // Emergency banner
    if (data.is_emergency) {
      html += `
        <div class="emergency-banner">
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M10.29 3.86L1.82 18a2 2 0 001.71 3h16.94a2 2 0 001.71-3L13.71 3.86a2 2 0 00-3.42 0z"/>
            <line x1="12" y1="9" x2="12" y2="13"/>
            <line x1="12" y1="17" x2="12.01" y2="17"/>
          </svg>
          ⚠ Emergency detected — Please call emergency services (911) immediately if this is a life-threatening situation.
        </div>
      `;
    }

    // Follow-up suggestions
    const followUps = data.follow_up_suggestions || data.suggestions || [];
    if (followUps.length > 0) {
      html += '<div class="followup-chips">';
      followUps.forEach(suggestion => {
        html += `<button class="followup-chip">${this.escapeHTML(suggestion)}</button>`;
      });
      html += '</div>';
    }

    // Medical disclaimer (collapsible)
    if (data.intent && data.intent.name !== 'greeting' && data.intent.name !== 'error') {
      html += `
        <div class="disclaimer">
          <div class="disclaimer-header">
            <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <circle cx="12" cy="12" r="10"/>
              <line x1="12" y1="16" x2="12" y2="12"/>
              <line x1="12" y1="8" x2="12.01" y2="8"/>
            </svg>
            Medical Disclaimer (click to expand)
          </div>
          <div class="disclaimer-text">
            This AI assistant provides general health information only and is not a substitute for professional medical advice, diagnosis, or treatment. Always seek the advice of your physician or other qualified health provider with any questions you may have regarding a medical condition.
          </div>
        </div>
      `;
    }

    return html;
  }

  /**
   * Show typing indicator animation
   */
  showTypingIndicator() {
    const indicator = document.createElement('div');
    indicator.className = 'typing-indicator';
    indicator.id = 'typing-indicator';
    indicator.innerHTML = `
      <div class="message-avatar">
        <svg width="18" height="18" viewBox="0 0 32 32" fill="none">
          <rect x="6" y="13" width="20" height="6" rx="2" fill="currentColor"/>
          <rect x="13" y="6" width="6" height="20" rx="2" fill="currentColor"/>
        </svg>
      </div>
      <div class="typing-dots">
        <span class="typing-dot"></span>
        <span class="typing-dot"></span>
        <span class="typing-dot"></span>
      </div>
    `;

    this.chatMessages.appendChild(indicator);
    this.scrollToBottom();
  }

  /**
   * Hide typing indicator
   */
  hideTypingIndicator() {
    const indicator = document.getElementById('typing-indicator');
    if (indicator) indicator.remove();
  }

  /**
   * Handle quick action chip clicks
   * @param {string} action
   */
  handleQuickAction(action) {
    const actionMessages = {
      'Check symptoms': 'I want to check my symptoms. I have been experiencing some health issues recently.',
      'Medication info': 'I need information about a medication I\'m taking.',
      'Book appointment': 'I would like to book a medical appointment.',
      'Emergency': 'I have a medical emergency and need immediate help.'
    };

    const message = actionMessages[action] || action;
    this.chatInput.value = message;
    this.handleSend();
  }

  /**
   * Clear chat history
   */
  async clearHistory() {
    try {
      await this.app.apiRequest('/chat/history', 'DELETE');
    } catch (e) {
      // API might not support this — that's okay
    }

    this.chatMessages.innerHTML = '';
    this.loadGreeting();
    this.app.showToast('Chat history cleared', 'success');
  }

  /**
   * Smooth scroll chat to the latest message
   */
  scrollToBottom() {
    requestAnimationFrame(() => {
      this.chatContainer.scrollTo({
        top: this.chatContainer.scrollHeight,
        behavior: 'smooth'
      });
    });
  }

  /**
   * Format intent name for display
   * @param {string} name
   * @returns {string}
   */
  formatIntentName(name) {
    return name
      .replace(/_/g, ' ')
      .replace(/\b\w/g, c => c.toUpperCase());
  }

  /**
   * Escape HTML to prevent XSS
   * @param {string} str
   * @returns {string}
   */
  escapeHTML(str) {
    const div = document.createElement('div');
    div.textContent = str;
    return div.innerHTML;
  }
}
