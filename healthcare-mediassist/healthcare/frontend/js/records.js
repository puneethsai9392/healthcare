/* ================================================================
   MediAssist AI — Medical Records Controller
   ================================================================ */

class RecordsController {
  /**
   * @param {App} app - Main application instance
   */
  constructor(app) {
    this.app = app;
    this.sampleRecords = {
      clinical_note: `Patient presents with persistent headache for 3 days, accompanied by fever (101.2°F) and nausea. Blood pressure 140/90. Currently taking ibuprofen 400mg twice daily and metformin 500mg for type 2 diabetes. Physical examination reveals tenderness in the frontal region. Recommend CT scan to rule out sinusitis. Prescribed amoxicillin 500mg three times daily for 7 days.`,
      lab_report: `Complete Blood Count (CBC) Results: WBC 11,500/μL (elevated), RBC 4.5 million/μL (normal), Hemoglobin 13.2 g/dL (normal), Platelets 250,000/μL (normal). Comprehensive Metabolic Panel: Glucose 185 mg/dL (elevated - suggests diabetes), Creatinine 1.1 mg/dL (normal), BUN 18 mg/dL (normal). HbA1c 7.8% (above target for diabetes management). Lipid Panel: Total Cholesterol 240 mg/dL (elevated), LDL 160 mg/dL (elevated), HDL 42 mg/dL (low).`,
      prescription: `Rx for John Doe, DOB: 03/15/1975. Diagnosis: Hypertension, Type 2 Diabetes. 1) Lisinopril 10mg - Take one tablet by mouth daily. 2) Metformin 1000mg - Take one tablet by mouth twice daily with meals. 3) Atorvastatin 20mg - Take one tablet by mouth at bedtime. 4) Aspirin 81mg - Take one tablet by mouth daily. Refills: 3. Follow up in 3 months for BP check and HbA1c.`
    };
  }

  /**
   * Initialize records controller
   */
  init() {
    this.textarea = document.getElementById('records-textarea');
    this.recordTypeSelect = document.getElementById('record-type-select');
    this.btnAnalyze = document.getElementById('btn-analyze');
    this.entityStats = document.getElementById('records-entity-stats');
    this.highlightedText = document.getElementById('records-highlighted-text');
    this.entitiesList = document.getElementById('records-entities-list');

    this.setupEventListeners();
  }

  /**
   * Set up event listeners
   */
  setupEventListeners() {
    // Analyze button
    this.btnAnalyze.addEventListener('click', () => this.analyzeRecord());

    // Sample record buttons
    document.querySelectorAll('[data-sample]').forEach(btn => {
      btn.addEventListener('click', () => {
        this.loadSampleRecord(btn.dataset.sample);
      });
    });

    // Also allow Ctrl+Enter to analyze
    this.textarea.addEventListener('keydown', (e) => {
      if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) {
        e.preventDefault();
        this.analyzeRecord();
      }
    });
  }

  /**
   * Analyze the entered medical record
   */
  async analyzeRecord() {
    const text = this.textarea.value.trim();
    if (!text) {
      this.app.showToast('Please enter or paste a medical record to analyze', 'warning');
      return;
    }

    const recordType = this.recordTypeSelect.value;
    this.btnAnalyze.disabled = true;
    this.btnAnalyze.innerHTML = `
      <svg class="spin" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
        <path d="M21 12a9 9 0 11-6.219-8.56"/>
      </svg>
      Analyzing...
    `;

    try {
      const data = await this.app.apiRequest('/records/analyze', 'POST', {
        text: text,
        record_type: recordType
      });

      this.displayResults(data, text);
      this.app.showToast('Record analyzed successfully', 'success');
    } catch (error) {
      this.app.showToast(error.message || 'Failed to analyze record', 'error');
    } finally {
      this.btnAnalyze.disabled = false;
      this.btnAnalyze.innerHTML = `
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>
        Analyze Record
      `;
    }
  }

  /**
   * Display analysis results
   * @param {object} data - API response
   * @param {string} originalText - The original text that was analyzed
   */
  displayResults(data, originalText) {
    const entities = data.entities || [];

    // Update highlighted text
    if (entities.length > 0) {
      this.highlightedText.innerHTML = this.highlightEntities(originalText, entities);
    } else {
      this.highlightedText.innerHTML = '<p class="empty-state-text">No entities were extracted from this text.</p>';
    }

    // Update entity stats
    this.updateEntityStats(entities);

    // Group entities by type and display
    this.displayGroupedEntities(entities);
  }

  /**
   * Highlight entities within the original text
   * @param {string} text - Original medical text
   * @param {Array} entities - Extracted entities
   * @returns {string} HTML with highlighted spans
   */
  highlightEntities(text, entities) {
    // Sort entities by position (longest match first for overlapping)
    const sortedEntities = [...entities].sort((a, b) => {
      const textA = a.value || a.text || a.word || '';
      const textB = b.value || b.text || b.word || '';
      return textB.length - textA.length;
    });

    let result = text;
    const replacements = [];

    sortedEntities.forEach(entity => {
      const entityText = entity.value || entity.text || entity.word || '';
      const type = (entity.type || entity.entity_type || 'unknown').toLowerCase();

      if (!entityText) return;

      // Find all occurrences, case-insensitive
      const regex = new RegExp(this.escapeRegex(entityText), 'gi');
      let match;
      while ((match = regex.exec(text)) !== null) {
        replacements.push({
          start: match.index,
          end: match.index + match[0].length,
          original: match[0],
          type: type
        });
      }
    });

    // Remove overlapping replacements (keep longer ones)
    const filtered = [];
    replacements
      .sort((a, b) => a.start - b.start || (b.end - b.start) - (a.end - a.start))
      .forEach(rep => {
        const overlaps = filtered.some(f =>
          (rep.start >= f.start && rep.start < f.end) ||
          (rep.end > f.start && rep.end <= f.end)
        );
        if (!overlaps) filtered.push(rep);
      });

    // Apply replacements from end to start to preserve indices
    filtered
      .sort((a, b) => b.start - a.start)
      .forEach(rep => {
        const before = result.substring(0, rep.start);
        const after = result.substring(rep.end);
        result = before +
          `<span class="entity-highlight ${rep.type}" title="${rep.type.toUpperCase()}">${this.escapeHTML(rep.original)}</span>` +
          after;
      });

    return result;
  }

  /**
   * Display entities grouped by type
   * @param {Array} entities
   */
  displayGroupedEntities(entities) {
    const groups = {};
    const colorMap = {
      symptom: 'var(--color-amber)',
      medication: 'var(--color-teal)',
      diagnosis: 'var(--color-purple)',
      body_part: 'var(--color-blue)',
      dosage: 'var(--color-green)'
    };

    entities.forEach(entity => {
      const type = (entity.type || entity.entity_type || 'unknown').toLowerCase();
      if (!groups[type]) groups[type] = [];
      groups[type].push(entity);
    });

    if (Object.keys(groups).length === 0) {
      this.entitiesList.innerHTML = '<p class="empty-state-text">No entities found.</p>';
      return;
    }

    let html = '';
    Object.entries(groups).forEach(([type, items]) => {
      const color = colorMap[type] || 'var(--color-text-secondary)';
      html += `
        <div class="entity-group">
          <div class="entity-group-header">
            <span class="entity-group-dot" style="background: ${color}"></span>
            <span style="color: ${color}">${type.replace(/_/g, ' ')} (${items.length})</span>
          </div>
          <div class="entity-group-items">
            ${items.map(item => this.createEntityCard(item)).join('')}
          </div>
        </div>
      `;
    });

    this.entitiesList.innerHTML = html;
  }

  /**
   * Create a styled entity card/pill
   * @param {object} entity
   * @returns {string} HTML
   */
  createEntityCard(entity) {
    const type = (entity.type || entity.entity_type || 'unknown').toLowerCase();
    const value = entity.value || entity.text || entity.word || '';
    const confidence = entity.confidence ? Math.round(entity.confidence * 100) : null;

    return `
      <span class="entity-pill ${type}" title="${confidence ? confidence + '% confidence' : type.toUpperCase()}">
        ${this.escapeHTML(value)}
        ${confidence ? `<span style="opacity:0.6; font-size:0.6rem;">${confidence}%</span>` : ''}
      </span>
    `;
  }

  /**
   * Update entity statistics summary cards
   * @param {Array} entities
   */
  updateEntityStats(entities) {
    const counts = {};
    const colorMap = {
      symptom: { color: 'var(--color-amber)', bg: 'var(--color-amber-dim)' },
      medication: { color: 'var(--color-teal)', bg: 'var(--color-teal-dim)' },
      diagnosis: { color: 'var(--color-purple)', bg: 'var(--color-purple-dim)' },
      body_part: { color: 'var(--color-blue)', bg: 'var(--color-blue-dim)' },
      dosage: { color: 'var(--color-green)', bg: 'var(--color-green-dim)' }
    };

    entities.forEach(entity => {
      const type = (entity.type || entity.entity_type || 'unknown').toLowerCase();
      counts[type] = (counts[type] || 0) + 1;
    });

    if (Object.keys(counts).length === 0) {
      this.entityStats.innerHTML = '';
      return;
    }

    let html = '';
    Object.entries(counts).forEach(([type, count]) => {
      const colors = colorMap[type] || { color: 'var(--color-text-secondary)', bg: 'rgba(255,255,255,0.04)' };
      html += `
        <div class="entity-stat-card" style="background: ${colors.bg}; border-color: ${colors.color}20;">
          <div class="entity-stat-count" style="color: ${colors.color}">${count}</div>
          <div class="entity-stat-label" style="color: ${colors.color}">${type.replace(/_/g, ' ')}</div>
        </div>
      `;
    });

    this.entityStats.innerHTML = html;
  }

  /**
   * Load a sample medical record
   * @param {string} type - 'clinical_note' | 'lab_report' | 'prescription'
   */
  loadSampleRecord(type) {
    const sample = this.sampleRecords[type];
    if (sample) {
      this.textarea.value = sample;
      this.recordTypeSelect.value = type;
      this.app.showToast(`Loaded sample ${type.replace(/_/g, ' ')}`, 'info');
    }
  }

  /**
   * Escape special regex characters
   * @param {string} str
   * @returns {string}
   */
  escapeRegex(str) {
    return str.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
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
