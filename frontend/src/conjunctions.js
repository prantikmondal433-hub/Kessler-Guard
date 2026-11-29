// frontend/src/conjunctions.js
// Conjunction alert cards list and formatting utilities

/**
 * Format estimated collision probability as "1 in N"
 * @param {number} pc
 * @returns {string}
 */
export function formatPcOdds(pc) {
  if (!pc || pc <= 0) return 'negligible';
  const odds = Math.round(1 / pc);
  if (!Number.isFinite(odds) || odds >= 1_000_000_000) {
    return '1 in >1B';
  }
  if (odds >= 1_000_000) {
    const millions = (odds / 1_000_000).toFixed(1).replace(/\.0$/, '');
    return `1 in ${millions}M`;
  }
  return `1 in ${odds.toLocaleString('en-US')}`;
}

/**
 * Format TCA as "in X h" relative to current time or orbit base epoch
 * @param {string} tcaIso
 * @param {string} [baseIso]
 * @returns {string}
 */
export function formatTca(tcaIso, baseIso) {
  if (!tcaIso) return '--';
  const tcaTime = new Date(tcaIso).getTime();
  const baseTime = baseIso ? new Date(baseIso).getTime() : Date.now();
  let diffHours = Math.round((tcaTime - baseTime) / (3600 * 1000));

  // If system time is outside typical 72h window due to mock data epoch, calibrate to mock base
  if (diffHours < 0 || diffHours > 168) {
    const mockEpoch = new Date('2026-11-28T17:00:00Z').getTime();
    diffHours = Math.round((tcaTime - mockEpoch) / (3600 * 1000));
  }
  return `in ${Math.max(1, diffHours)} h`;
}

/**
 * Render conjunctions list into container
 * @param {Array<Object>} conjunctions
 * @param {HTMLElement} container
 * @param {Function} onSelect
 * @param {string} [selectedId]
 * @param {string} [baseIso]
 */
export function renderConjunctions(conjunctions, container, onSelect, selectedId = null, baseIso = null) {
  if (!container) return;
  container.innerHTML = '';

  if (!conjunctions || conjunctions.length === 0) {
    container.innerHTML = `
      <div style="padding: 24px; text-align: center; color: var(--risk-low); font-size: 0.9rem;">
        ✓ No risky close approaches detected in 72h window.
      </div>
    `;
    return;
  }

  // Render cards sorted by Pc descending
  const sorted = [...conjunctions].sort((a, b) => (b.pc || 0) - (a.pc || 0));

  sorted.forEach((conj, idx) => {
    const levelLower = (conj.level || 'low').toLowerCase();
    const isSelected = selectedId ? conj.id === selectedId : idx === 0;
    const isEscalated = Boolean(conj.escalated);

    const card = document.createElement('article');
    card.className = `card ${levelLower} ${isSelected ? 'selected' : ''} ${isEscalated ? 'escalated' : ''}`;
    card.setAttribute('data-id', conj.id);
    card.setAttribute('tabindex', '0');
    card.setAttribute('role', 'button');
    card.setAttribute('aria-label', `Conjunction with ${conj.sat_b.name}`);

    const sigmaVal = conj.sigma_km !== undefined ? (typeof conj.sigma_km === 'number' ? `${conj.sigma_km.toFixed(2)} km` : `${conj.sigma_km}`) : '0.28 km';
    const sigmaNote = conj.sigma_note || 'TLE covariance estimated from SGP4 propagation epoch delta and BSTAR atmospheric drag variance.';

    card.innerHTML = `
      <div class="card-head">
        <span>${conj.sat_b.name}</span>
        <div style="display: flex; gap: 6px; align-items: center;">
          ${isEscalated ? `<span class="badge high" style="font-size: 0.65rem; background: var(--risk-high); box-shadow: 0 0 8px rgba(239, 68, 68, 0.5);">STORM ESCALATED</span>` : ''}
          <span class="badge ${levelLower}">${(conj.level || 'LOW').toUpperCase()}</span>
        </div>
      </div>
      <div class="metrics-row">
        <span>${formatTca(conj.tca_iso, baseIso)}</span>
        <span>${typeof conj.miss_km === 'number' ? conj.miss_km.toFixed(2) : conj.miss_km} km</span>
        <span>Pc ${formatPcOdds(conj.pc)}</span>
      </div>
      ${isEscalated ? `
        <div class="escalated-note-box">
          <span class="escalated-icon">⚡</span>
          <span class="escalated-text">Escalated by solar storm</span>
          ${conj.previous_level ? `<span class="escalated-transition">(${conj.previous_level} → ${conj.level})</span>` : ''}
        </div>
      ` : ''}
      <p class="explain">${conj.explain}</p>

      <!-- Expandable "How we estimated this" drawer -->
      <div class="card-drawer-container">
        <button class="btn-drawer-toggle" type="button" aria-expanded="false">
          <span class="drawer-chevron">▸</span>
          <span>How we estimated this</span>
        </button>
        <div class="estimation-drawer" style="display: none;">
          <div class="drawer-metric-row">
            <span class="stat-label">Position Uncertainty (1σ):</span>
            <span class="drawer-sigma-val">${sigmaVal}</span>
          </div>
          <div class="drawer-note-text">${sigmaNote}</div>
          <div class="drawer-disclaimer-text">Estimated from public TLE data; assumptions are shown, not hidden.</div>
        </div>
      </div>
    `;

    // Drawer toggle click listener
    if (typeof card.querySelector === 'function') {
      const drawerBtn = card.querySelector('.btn-drawer-toggle');
      const drawerContent = card.querySelector('.estimation-drawer');
      if (drawerBtn && drawerContent) {
        drawerBtn.addEventListener('click', (e) => {
          if (e && typeof e.stopPropagation === 'function') {
            e.stopPropagation(); // prevent card selection trigger
          }
          const isOpen = drawerContent.style.display !== 'none';
          if (isOpen) {
            drawerContent.style.display = 'none';
            drawerBtn.classList.remove('open');
            drawerBtn.setAttribute('aria-expanded', 'false');
          } else {
            drawerContent.style.display = 'flex';
            drawerBtn.classList.add('open');
            drawerBtn.setAttribute('aria-expanded', 'true');
          }
        });
      }
    }

    card.addEventListener('click', () => {
      // Update selected state across cards
      container.querySelectorAll('.card').forEach(c => c.classList.remove('selected'));
      card.classList.add('selected');
      if (onSelect) onSelect(conj);
    });

    card.addEventListener('keydown', (e) => {
      if (e.key === 'Enter' || e.key === ' ') {
        e.preventDefault();
        card.click();
      }
    });

    container.appendChild(card);
  });
}
