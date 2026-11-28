// frontend/src/main.js
// Kessler Guard Mission Control Main Entrypoint

import { initGlobe, drawOrbit, showEncounter, clearEncounter } from './globe.js';
import { getSatellites, getOrbit, getConjunctions, getDemo, planBurn } from './api.js';
import { renderConjunctions, formatPcOdds, formatTca } from './conjunctions.js';

let currentNorad = 25544; // Default: ISS (ZARYA)
let currentSatName = 'ISS (ZARYA)';
let satellitesList = [];
let currentConjunctions = [];
let selectedConjunction = null;
let currentOrbitBaseIso = null;

// DOM Elements
const satSelect = document.getElementById('satSelect');
const globeCaption = document.getElementById('globeCaption');
const summaryText = document.getElementById('summaryText');
const conjunctionsTitle = document.getElementById('conjunctionsTitle');
const conjunctionsList = document.getElementById('conjunctionsList');
const demoBtn = document.getElementById('demoBtn');
const demoTag = document.getElementById('demoTag');

// Burn panel elements
const planBurnBtn = document.getElementById('planBurnBtn');
const statDv = document.getElementById('statDv');
const statFuel = document.getElementById('statFuel');
const statPcBefore = document.getElementById('statPcBefore');
const statPcAfter = document.getElementById('statPcAfter');
const rescreenBadge = document.getElementById('rescreenBadge');
const rescreenList = document.getElementById('rescreenList');

/**
 * Initialize application
 */
async function init() {
  try {
    // 1. Initialize 3D Cesium Globe
    initGlobe('cesiumContainer');

    // 2. Load Satellite list
    satellitesList = await getSatellites();
    populateSatelliteSelect(satellitesList);

    // 3. Load initial orbit track & conjunctions for default satellite
    await switchSatellite(currentNorad, currentSatName);
  } catch (err) {
    console.error('Initialization error:', err);
    summaryText.innerHTML = `<strong style="color: var(--risk-high);">Error:</strong> Failed to load initial mission data.`;
  }
}

/**
 * Populate satellite dropdown selector
 */
function populateSatelliteSelect(sats) {
  if (!satSelect || !sats || sats.length === 0) return;
  satSelect.innerHTML = '';
  sats.forEach(sat => {
    const opt = document.createElement('option');
    opt.value = sat.norad;
    opt.textContent = `${sat.name} — NORAD ${sat.norad}`;
    if (sat.norad === currentNorad) {
      opt.selected = true;
    }
    satSelect.appendChild(opt);
  });

  satSelect.addEventListener('change', async (e) => {
    const noradId = parseInt(e.target.value, 10);
    const selected = sats.find(s => s.norad === noradId);
    const name = selected ? selected.name : `NORAD ${noradId}`;
    await switchSatellite(noradId, name);
  });
}

/**
 * Switch selected satellite, load orbit, and fetch conjunctions
 */
async function switchSatellite(noradId, name) {
  currentNorad = noradId;
  currentSatName = name;
  resetBurnPanel();

  if (globeCaption) {
    globeCaption.textContent = `3D CesiumJS Orbit Viewport — ${name} (NORAD ${noradId})`;
  }

  summaryText.innerHTML = `<strong>Tracking:</strong> Loading orbit trajectory and screening approaches for ${name}...`;

  // Show skeleton loader in conjunctions panel
  showConjunctionsSkeleton();

  try {
    // Fetch orbit and conjunctions in parallel
    const [orbitPoints, conjunctions] = await Promise.all([
      getOrbit(noradId, 100),
      getConjunctions(noradId, 72)
    ]);

    currentOrbitBaseIso = orbitPoints && orbitPoints.length > 0 ? orbitPoints[0].t_iso : null;
    currentConjunctions = conjunctions || [];

    // Draw primary orbit on 3D globe
    drawOrbit(orbitPoints, name);

    // Update conjunction list count and render cards
    conjunctionsTitle.textContent = `Conjunctions (${currentConjunctions.length})`;
    renderConjunctions(
      currentConjunctions,
      conjunctionsList,
      onSelectConjunction,
      null,
      currentOrbitBaseIso
    );

    // Select the first (highest risk) conjunction by default
    if (currentConjunctions.length > 0) {
      const topConj = currentConjunctions[0];
      onSelectConjunction(topConj);
    } else {
      clearEncounter();
      summaryText.innerHTML = `<strong>Clear:</strong> ${name} (NORAD ${noradId}) — No risky encounters in 72h screening window.`;
    }
  } catch (err) {
    console.error('Failed to load satellite data:', err);
    summaryText.innerHTML = `<strong style="color: var(--risk-watch);">Warning:</strong> Could not load telemetry for ${name}.`;
    conjunctionsList.innerHTML = `
      <div style="padding: 16px; color: var(--risk-watch); font-size: 0.85rem;">
        Failed to load conjunction data. Offline snapshot fallback active.
      </div>
    `;
  }
}

/**
 * Handler when a conjunction card is clicked
 */
function onSelectConjunction(conj) {
  selectedConjunction = conj;

  // Fly camera to encounter & show pulsing marker + second object
  showEncounter(conj);

  // Update summary bar with plain-English event breakdown
  const timeStr = formatTca(conj.tca_iso, currentOrbitBaseIso);
  const oddsStr = formatPcOdds(conj.pc);
  summaryText.innerHTML = `<strong>Alert:</strong> ${conj.sat_b.name} passes ${conj.miss_km} km from ${conj.sat_a.name} ${timeStr} — Estimated risk ${oddsStr}.`;

  // Update burn panel readiness
  updateBurnPanelForConjunction(conj);
}

/**
 * Show loading skeleton in conjunction panel
 */
function showConjunctionsSkeleton() {
  conjunctionsList.innerHTML = `
    <div class="skeleton"></div>
    <div class="skeleton"></div>
    <div class="skeleton"></div>
  `;
}

/**
 * Reset avoidance burn panel
 */
function resetBurnPanel() {
  statDv.textContent = '--';
  statFuel.textContent = '--';
  statPcBefore.textContent = '--';
  statPcAfter.textContent = '--';
  rescreenBadge.style.display = 'none';
  if (rescreenList) rescreenList.style.display = 'none';
  planBurnBtn.disabled = true;
}

/**
 * Update burn panel when conjunction is selected
 */
function updateBurnPanelForConjunction(conj) {
  statPcBefore.textContent = conj.pc < 1e-3 ? conj.pc.toExponential(1) : conj.pc.toFixed(4);
  statPcAfter.textContent = '--';
  statDv.textContent = '--';
  statFuel.textContent = '--';
  rescreenBadge.style.display = 'none';
  planBurnBtn.disabled = false;
  planBurnBtn.setAttribute('data-id', conj.id);
}

// Start application on load
window.addEventListener('DOMContentLoaded', init);
