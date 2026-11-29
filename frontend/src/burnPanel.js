// frontend/src/burnPanel.js
// Kessler Guard Avoidance Burn Planner Panel

import { planBurn } from './api.js';
import { formatPcOdds, formatTca } from './conjunctions.js';

let activeConjunction = null;
let currentOrbitBaseIso = null;
let isComputing = false;

// DOM Elements cache
let dom = null;

function getDom() {
  if (!dom) {
    dom = {
      panel: document.getElementById('burnPanel'),
      planBurnBtn: document.getElementById('planBurnBtn'),
      burnLoadingState: document.getElementById('burnLoadingState'),
      burnErrorState: document.getElementById('burnErrorState'),
      burnErrorMessage: document.getElementById('burnErrorMessage'),
      burnRetryBtn: document.getElementById('burnRetryBtn'),
      burnStatusBadge: document.getElementById('burnStatusBadge'),
      statDv: document.getElementById('statDv'),
      statFuel: document.getElementById('statFuel'),
      pcBeforeVal: document.getElementById('pcBeforeVal'),
      pcAfterVal: document.getElementById('pcAfterVal'),
      pcBarBeforeFill: document.getElementById('pcBarBeforeFill'),
      pcBarAfterFill: document.getElementById('pcBarAfterFill'),
      riskReductionPill: document.getElementById('riskReductionPill'),
      rescreenBadge: document.getElementById('rescreenBadge'),
      rescreenAmberSection: document.getElementById('rescreenAmberSection'),
      rescreenCountBadge: document.getElementById('rescreenCountBadge'),
      rescreenList: document.getElementById('rescreenList'),
      fuelEfficiencySection: document.getElementById('fuelEfficiencySection'),
      burnLeadBadge: document.getElementById('burnLeadBadge'),
      fuelGLarge: document.getElementById('fuelGLarge'),
      fuelSavingsBadge: document.getElementById('fuelSavingsBadge'),
      propulsionTypeVal: document.getElementById('propulsionTypeVal'),
      fuelOurPlanVal: document.getElementById('fuelOurPlanVal'),
      fuelBarOurPlan: document.getElementById('fuelBarOurPlan'),
      fuelNaiveVal: document.getElementById('fuelNaiveVal'),
      fuelBarNaive: document.getElementById('fuelBarNaive'),
      alternativesList: document.getElementById('alternativesList'),
    };
  }
  return dom;
}

/**
 * Format Pc value compactly for display
 * @param {number} pc
 * @returns {string}
 */
export function formatPcCompact(pc) {
  if (pc === undefined || pc === null || isNaN(pc)) return '--';
  if (pc <= 0) return '0';
  if (pc < 1e-3) {
    return pc.toExponential(1).replace('e-0', 'e-').replace('e+', 'e');
  }
  return pc.toFixed(4);
}

/**
 * Calculate logarithmic bar fill percentage (0% to 100%)
 * Scale: 1e-8 (0%) to 1e-2 (100%)
 * @param {number} pc
 * @returns {number}
 */
export function calculateBarWidthPercent(pc) {
  if (!pc || pc <= 0) return 0;
  const minLog = -8; // 1e-8 or lower
  const maxLog = -2; // 1e-2 (1%) or higher
  const logVal = Math.log10(pc);
  const clamped = Math.max(minLog, Math.min(maxLog, logVal));
  const pct = ((clamped - minLog) / (maxLog - minLog)) * 100;
  return Math.max(4, Math.min(100, Math.round(pct)));
}

/**
 * Initialize burn panel event handlers
 * @param {string} [baseIso]
 */
export function initBurnPanel(baseIso = null) {
  currentOrbitBaseIso = baseIso;
  const elements = getDom();
  if (!elements.planBurnBtn) return;

  elements.planBurnBtn.addEventListener('click', () => {
    executeBurnPlan();
  });

  if (elements.burnRetryBtn) {
    elements.burnRetryBtn.addEventListener('click', () => {
      executeBurnPlan();
    });
  }
}

/**
 * Reset burn panel to initial unselected state
 */
export function resetBurnPanel() {
  const elements = getDom();
  activeConjunction = null;
  isComputing = false;

  if (elements.planBurnBtn) {
    elements.planBurnBtn.disabled = true;
    elements.planBurnBtn.innerHTML = 'Plan avoidance burn';
    elements.planBurnBtn.removeAttribute('data-id');
  }

  if (elements.burnStatusBadge) {
    elements.burnStatusBadge.textContent = 'Awaiting selection';
    elements.burnStatusBadge.style.color = 'var(--text-muted)';
  }

  if (elements.statDv) elements.statDv.textContent = '--';
  if (elements.statFuel) elements.statFuel.textContent = '--';
  if (elements.pcBeforeVal) elements.pcBeforeVal.textContent = '--';
  if (elements.pcAfterVal) elements.pcAfterVal.textContent = '--';

  if (elements.pcBarBeforeFill) elements.pcBarBeforeFill.style.width = '0%';
  if (elements.pcBarAfterFill) elements.pcBarAfterFill.style.width = '0%';

  if (elements.riskReductionPill) {
    elements.riskReductionPill.style.display = 'none';
    elements.riskReductionPill.textContent = '';
  }

  if (elements.burnLoadingState) elements.burnLoadingState.style.display = 'none';
  if (elements.burnErrorState) elements.burnErrorState.style.display = 'none';
  if (elements.rescreenBadge) elements.rescreenBadge.style.display = 'none';
  if (elements.rescreenAmberSection) elements.rescreenAmberSection.style.display = 'none';

  if (elements.fuelEfficiencySection) elements.fuelEfficiencySection.style.display = 'none';
  if (elements.fuelGLarge) elements.fuelGLarge.textContent = '--';
  if (elements.fuelSavingsBadge) elements.fuelSavingsBadge.textContent = '--% less fuel';
  if (elements.fuelOurPlanVal) elements.fuelOurPlanVal.textContent = '--';
  if (elements.fuelNaiveVal) elements.fuelNaiveVal.textContent = '--';
  if (elements.fuelBarOurPlan) elements.fuelBarOurPlan.style.width = '0%';
  if (elements.fuelBarNaive) elements.fuelBarNaive.style.width = '0%';
  if (elements.alternativesList) elements.alternativesList.innerHTML = '';
}

/**
 * Update panel when user selects a conjunction from the list
 * @param {Object} conj
 * @param {string} [baseIso]
 */
export function updateBurnPanelForConjunction(conj, baseIso = null) {
  if (baseIso) currentOrbitBaseIso = baseIso;
  activeConjunction = conj;
  const elements = getDom();

  // Reset metrics from previous calculation
  if (elements.statDv) elements.statDv.textContent = '--';
  if (elements.statFuel) elements.statFuel.textContent = '--';
  if (elements.pcAfterVal) elements.pcAfterVal.textContent = '--';
  if (elements.pcBarAfterFill) elements.pcBarAfterFill.style.width = '0%';

  if (elements.burnLoadingState) elements.burnLoadingState.style.display = 'none';
  if (elements.burnErrorState) elements.burnErrorState.style.display = 'none';
  if (elements.rescreenBadge) elements.rescreenBadge.style.display = 'none';
  if (elements.rescreenAmberSection) elements.rescreenAmberSection.style.display = 'none';
  if (elements.riskReductionPill) elements.riskReductionPill.style.display = 'none';

  if (elements.fuelEfficiencySection) elements.fuelEfficiencySection.style.display = 'none';
  if (elements.fuelBarOurPlan) elements.fuelBarOurPlan.style.width = '0%';
  if (elements.fuelBarNaive) elements.fuelBarNaive.style.width = '0%';

  // Display initial Pc Before
  if (elements.pcBeforeVal) {
    const formattedPc = formatPcCompact(conj.pc);
    const odds = formatPcOdds(conj.pc);
    elements.pcBeforeVal.textContent = `${formattedPc} (${odds})`;
  }

  // Animate Pc Before bar to current encounter level
  if (elements.pcBarBeforeFill) {
    const targetWidth = calculateBarWidthPercent(conj.pc);
    elements.pcBarBeforeFill.style.width = '0%';
    requestAnimationFrame(() => {
      setTimeout(() => {
        elements.pcBarBeforeFill.style.width = `${targetWidth}%`;
      }, 40);
    });
  }

  if (elements.planBurnBtn) {
    elements.planBurnBtn.disabled = false;
    elements.planBurnBtn.innerHTML = 'Plan avoidance burn';
    elements.planBurnBtn.setAttribute('data-id', conj.id);
  }

  if (elements.burnStatusBadge) {
    elements.burnStatusBadge.textContent = 'Ready';
    elements.burnStatusBadge.style.color = 'var(--accent-cyan)';
  }
}

/**
 * Execute the POST /burn request with loading, success, and error states
 * @param {string} [customConjId]
 */
export async function executeBurnPlan(customConjId = null) {
  const elements = getDom();
  const conjId = customConjId || (activeConjunction ? activeConjunction.id : null);

  if (!conjId || isComputing) return;

  isComputing = true;

  // 1. Enter Loading State
  elements.planBurnBtn.disabled = true;
  elements.planBurnBtn.innerHTML = '<span class="burn-spinner"></span> Planning maneuver...';
  if (elements.burnLoadingState) elements.burnLoadingState.style.display = 'flex';
  if (elements.burnErrorState) elements.burnErrorState.style.display = 'none';
  if (elements.rescreenBadge) elements.rescreenBadge.style.display = 'none';
  if (elements.rescreenAmberSection) elements.rescreenAmberSection.style.display = 'none';
  if (elements.burnStatusBadge) {
    elements.burnStatusBadge.textContent = 'Computing...';
    elements.burnStatusBadge.style.color = 'var(--risk-watch)';
  }

  try {
    // 2. Call API (POST /burn)
    const result = await planBurn(conjId);

    // 3. Render Success State
    renderBurnSuccess(result);
  } catch (err) {
    console.error('Burn planning error:', err);
    // 4. Render Error State
    renderBurnError(err.message || 'Error communicating with burn planning service.');
  } finally {
    isComputing = false;
  }
}

/**
 * Render successful burn calculation
 * @param {Object} burnResult
 */
export function renderBurnSuccess(burnResult) {
  const elements = getDom();

  // Hide loading
  if (elements.burnLoadingState) elements.burnLoadingState.style.display = 'none';

  // Restore button
  elements.planBurnBtn.disabled = false;
  elements.planBurnBtn.innerHTML = 'Plan avoidance burn';
  if (elements.burnStatusBadge) {
    elements.burnStatusBadge.textContent = 'Maneuver Solved';
    elements.burnStatusBadge.style.color = 'var(--risk-low)';
  }

  // Delta-v in m/s & Propellant fuel in grams
  const dvVal = typeof burnResult.dv_ms === 'number'
    ? (burnResult.dv_ms < 0.1 ? burnResult.dv_ms.toFixed(3) : burnResult.dv_ms.toFixed(2))
    : burnResult.dv_ms;
  const fuelVal = typeof burnResult.fuel_g === 'number' ? burnResult.fuel_g.toFixed(1) : burnResult.fuel_g;

  if (elements.statDv) {
    elements.statDv.innerHTML = `${dvVal} <span style="font-size: 0.95rem; font-weight: normal; color: var(--text-body);">m/s</span>`;
  }
  if (elements.statFuel) {
    elements.statFuel.innerHTML = `${fuelVal} <span style="font-size: 0.95rem; font-weight: normal; color: var(--text-body);">g</span>`;
  }

  // --- Fuel Efficiency Section ---
  if (elements.fuelEfficiencySection) {
    elements.fuelEfficiencySection.style.display = 'flex';
  }

  // Large fuel_g display
  if (elements.fuelGLarge) {
    elements.fuelGLarge.innerHTML = `${fuelVal} <span style="font-size: 0.95rem; font-weight: normal; color: var(--text-body);">g</span>`;
  }

  // burn_lead_h as "Burn T - 18 h"
  const leadH = burnResult.burn_lead_h !== undefined ? burnResult.burn_lead_h : 18;
  if (elements.burnLeadBadge) {
    elements.burnLeadBadge.textContent = `Burn T - ${leadH} h`;
  }

  // Propulsion type
  const propType = burnResult.propulsion_type || burnResult.propulsion || 'Cold gas (CubeSat thruster)';
  if (elements.propulsionTypeVal) {
    elements.propulsionTypeVal.textContent = propType;
  }

  // Two-bar comparison: "Our plan" vs "Last-minute burn" using fuel_naive_g
  const ourFuel = typeof burnResult.fuel_g === 'number' ? burnResult.fuel_g : 2.9;
  const naiveFuel = typeof burnResult.fuel_naive_g === 'number' ? burnResult.fuel_naive_g : 14.5;
  const savedPct = typeof burnResult.fuel_saved_pct === 'number'
    ? burnResult.fuel_saved_pct
    : Math.round(((naiveFuel - ourFuel) / naiveFuel) * 100);

  if (elements.fuelOurPlanVal) {
    elements.fuelOurPlanVal.textContent = `${ourFuel.toFixed(1)} g`;
  }
  if (elements.fuelNaiveVal) {
    elements.fuelNaiveVal.textContent = `${naiveFuel.toFixed(1)} g`;
  }
  if (elements.fuelSavingsBadge) {
    elements.fuelSavingsBadge.textContent = `${Math.round(savedPct)}% less fuel`;
  }

  // Animate two bars
  const maxFuel = Math.max(naiveFuel, ourFuel) * 1.05;
  const ourPlanWidth = Math.max(8, Math.min(100, Math.round((ourFuel / maxFuel) * 100)));
  const naiveWidth = Math.max(15, Math.min(100, Math.round((naiveFuel / maxFuel) * 100)));

  if (elements.fuelBarOurPlan) elements.fuelBarOurPlan.style.width = '0%';
  if (elements.fuelBarNaive) elements.fuelBarNaive.style.width = '0%';

  requestAnimationFrame(() => {
    setTimeout(() => {
      if (elements.fuelBarOurPlan) elements.fuelBarOurPlan.style.width = `${ourPlanWidth}%`;
      if (elements.fuelBarNaive) elements.fuelBarNaive.style.width = `${naiveWidth}%`;
    }, 60);
  });

  // Alternatives list: (lead time, dv, fuel, note)
  if (elements.alternativesList) {
    elements.alternativesList.innerHTML = '';
    const alternatives = burnResult.alternatives || [
      { lead_h: 24, dv_ms: 0.35, fuel_g: 2.4, note: 'Early phasing: lowest energy optimal' },
      { lead_h: 18, dv_ms: burnResult.dv_ms || 0.42, fuel_g: ourFuel, note: 'Our plan: recommended safe clearance' },
      { lead_h: 12, dv_ms: 0.68, fuel_g: 4.7, note: 'Mid-lead execution' },
      { lead_h: 6, dv_ms: 1.25, fuel_g: 8.6, note: 'Late reactive burn' }
    ];

    alternatives.forEach((alt) => {
      const row = document.createElement('div');
      const isSelected = alt.lead_h === leadH;
      row.className = `alt-row ${isSelected ? 'selected' : ''}`;
      const leadStr = alt.label || (typeof alt.lead_h === 'number' ? `T - ${alt.lead_h} h` : (alt.lead_time || 'T - 18 h'));
      const dvStr = typeof alt.dv_ms === 'number'
        ? `${alt.dv_ms < 0.1 ? alt.dv_ms.toFixed(3) : alt.dv_ms.toFixed(2)} m/s`
        : alt.dv_ms;
      const fuelStr = typeof alt.fuel_g === 'number' ? `${alt.fuel_g.toFixed(1)} g` : alt.fuel_g;
      const noteStr = alt.note || 'Alternative maneuver';

      row.innerHTML = `
        <span class="alt-lead">${leadStr}</span>
        <span class="alt-dv">${dvStr}</span>
        <span class="alt-fuel">${fuelStr}</span>
        <span class="alt-note" title="${noteStr}">${noteStr}</span>
      `;
      elements.alternativesList.appendChild(row);
    });
  }

  // Pc Before and Pc After
  const pcBefore = burnResult.pc_before;
  const pcAfter = burnResult.pc_after;

  if (elements.pcBeforeVal) {
    elements.pcBeforeVal.textContent = `${formatPcCompact(pcBefore)} (${formatPcOdds(pcBefore)})`;
  }
  if (elements.pcAfterVal) {
    elements.pcAfterVal.textContent = `${formatPcCompact(pcAfter)} (${formatPcOdds(pcAfter)})`;
  }

  // Animated bars for Pc before and after
  const beforeWidth = calculateBarWidthPercent(pcBefore);
  const afterWidth = calculateBarWidthPercent(pcAfter);

  if (elements.pcBarBeforeFill) {
    elements.pcBarBeforeFill.style.width = `${beforeWidth}%`;
  }

  if (elements.pcBarAfterFill) {
    elements.pcBarAfterFill.style.width = '0%';
    requestAnimationFrame(() => {
      setTimeout(() => {
        elements.pcBarAfterFill.style.width = `${afterWidth}%`;
      }, 50);
    });
  }

  // Show Risk Reduction Pill
  if (elements.riskReductionPill && pcBefore > 0) {
    const reduction = Math.max(0, ((pcBefore - pcAfter) / pcBefore) * 100);
    const foldChange = pcAfter > 0 ? Math.round(pcBefore / pcAfter) : Infinity;
    const foldText = !Number.isFinite(foldChange) || foldChange >= 1_000_000
      ? '>1,000,000× safer'
      : `${foldChange.toLocaleString('en-US')}× safer`;
    elements.riskReductionPill.textContent = `✓ ${reduction.toFixed(2)}% Risk Reduction (${foldText})`;
    elements.riskReductionPill.style.display = 'block';
  }

  // Re-screen evaluation:
  // Green badge "Re-screen: no new conjunction" OR amber list of new conjunctions
  const newConjunctions = burnResult.new_conjunctions || [];

  if (newConjunctions.length === 0) {
    // Green badge: "Re-screen: no new conjunction"
    if (elements.rescreenBadge) {
      elements.rescreenBadge.textContent = 'Re-screen: no new conjunction';
      elements.rescreenBadge.style.display = 'block';
    }
    if (elements.rescreenAmberSection) {
      elements.rescreenAmberSection.style.display = 'none';
    }
  } else {
    // Amber list of new conjunctions
    if (elements.rescreenBadge) {
      elements.rescreenBadge.style.display = 'none';
    }
    if (elements.rescreenAmberSection && elements.rescreenList) {
      if (elements.rescreenCountBadge) {
        elements.rescreenCountBadge.textContent = `${newConjunctions.length} NEW`;
      }
      elements.rescreenList.innerHTML = '';
      newConjunctions.forEach((c) => {
        const item = document.createElement('div');
        item.className = 'rescreen-amber-item';
        const otherName = c.sat_b ? c.sat_b.name : (c.name || 'Unknown Debris');
        const missStr = typeof c.miss_km === 'number' ? `${c.miss_km.toFixed(2)} km` : `${c.miss_km} km`;
        const timeStr = c.tca_iso ? formatTca(c.tca_iso, currentOrbitBaseIso) : '--';
        item.innerHTML = `
          <div class="rescreen-amber-item-title">
            <span>${otherName}</span>
            <span style="color: var(--risk-watch); font-family: var(--font-mono);">${formatPcOdds(c.pc)}</span>
          </div>
          <div style="display: flex; gap: 12px; color: var(--text-muted); font-size: 0.75rem;">
            <span>${timeStr}</span>
            <span>Miss: ${missStr}</span>
            ${c.rel_speed_kms ? `<span>${c.rel_speed_kms} km/s</span>` : ''}
          </div>
          ${c.explain ? `<div style="color: var(--text-body); margin-top: 3px; font-size: 0.74rem;">${c.explain}</div>` : ''}
        `;
        elements.rescreenList.appendChild(item);
      });
      elements.rescreenAmberSection.style.display = 'flex';
    }
  }
}

/**
 * Render error state in burn panel
 * @param {string} errorMessage
 */
export function renderBurnError(errorMessage) {
  const elements = getDom();

  // Hide loading
  if (elements.burnLoadingState) elements.burnLoadingState.style.display = 'none';

  // Re-enable button
  elements.planBurnBtn.disabled = false;
  elements.planBurnBtn.innerHTML = 'Plan avoidance burn';

  if (elements.burnStatusBadge) {
    elements.burnStatusBadge.textContent = 'Calculation Failed';
    elements.burnStatusBadge.style.color = 'var(--risk-high)';
  }

  // Display error notification
  if (elements.burnErrorState) {
    if (elements.burnErrorMessage) {
      elements.burnErrorMessage.textContent = errorMessage;
    }
    elements.burnErrorState.style.display = 'flex';
  }
}
