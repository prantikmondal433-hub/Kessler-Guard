// frontend/src/main.js
// Kessler Guard Mission Control Main Entrypoint

import { initGlobe, drawOrbit, showEncounter, clearEncounter } from './globe.js';
import { getSatellites, getOrbit, getConjunctions, getDemo } from './api.js';
import { renderConjunctions, formatPcOdds, formatTca } from './conjunctions.js';
import { initBurnPanel, resetBurnPanel, updateBurnPanelForConjunction } from './burnPanel.js';
import { initSpaceWeather, getIsStormSimulated } from './spaceWeather.js';

let currentNorad = 25544; // Default: ISS (ZARYA)
let currentSatName = 'ISS (ZARYA)';
let satellitesList = [];
let currentConjunctions = [];
let selectedConjunction = null;
let currentOrbitBaseIso = null;
let isDemoMode = false;

// DOM Elements
const satSelect = document.getElementById('satSelect');
const globeCaption = document.getElementById('globeCaption');
const summaryText = document.getElementById('summaryText');
const conjunctionsTitle = document.getElementById('conjunctionsTitle');
const conjunctionsList = document.getElementById('conjunctionsList');
const demoBtn = document.getElementById('demoBtn');
const demoTag = document.getElementById('demoTag');

/**
 * Initialize application
 */
async function init() {
  try {
    // 1. Initialize burn panel handlers
    initBurnPanel();

    // 2. Initialize Space Weather telemetry & storm simulation
    await initSpaceWeather(onWeatherChange);

    // 3. Initialize 3D Cesium Globe
    initGlobe('cesiumContainer');

    // 4. Setup Demo mode toggle
    if (demoBtn) {
      demoBtn.addEventListener('click', toggleDemoMode);
    }

    // 5. Load Satellite list
    satellitesList = await getSatellites();
    populateSatelliteSelect(satellitesList);

    // 6. Load initial orbit track & conjunctions for default satellite
    await switchSatellite(currentNorad, currentSatName);
  } catch (err) {
    console.error('Initialization error:', err);
    summaryText.innerHTML = `<strong style="color: var(--risk-high);">Error:</strong> Failed to load initial mission data.`;
  }
}

/**
 * Handle space weather changes (e.g. solar storm toggle)
 */
async function onWeatherChange(weatherCondition) {
  if (weatherCondition === 'storm') {
    summaryText.innerHTML = `<strong style="color: var(--risk-high);">Solar Storm Active:</strong> Upper atmosphere heating increases drag and inflates orbit uncertainty. Escalated conjunctions flagged.`;
  } else {
    summaryText.innerHTML = `<strong>Space Weather Nominal:</strong> Solar activity returned to baseline. Drag models normalized.`;
  }
  await reloadConjunctions();
}

/**
 * Reload conjunctions for current satellite taking weather state into account
 */
async function reloadConjunctions() {
  showConjunctionsSkeleton();
  const weather = getIsStormSimulated() ? 'storm' : null;
  const prevLevels = new Map(currentConjunctions.map(c => [c.id, c.level]));
  const rank = { LOW: 0, WATCH: 1, HIGH: 2 };
  try {
    const raw = isDemoMode ? await getDemo(weather) : await getConjunctions(currentNorad, 72, weather);
    currentConjunctions = (raw || []).map((c) => {
      const prev = prevLevels.get(c.id);
      if (weather === 'storm' && prev && (rank[c.level] || 0) > (rank[prev] || 0)) {
        return { ...c, escalated: true, previous_level: prev };
      }
      return c;
    });
    conjunctionsTitle.textContent = `Conjunctions (${currentConjunctions.length})`;
    renderConjunctions(
      currentConjunctions,
      conjunctionsList,
      onSelectConjunction,
      selectedConjunction ? selectedConjunction.id : null,
      currentOrbitBaseIso
    );
    if (currentConjunctions.length > 0) {
      // Find previously selected or fallback to top risk
      const toSelect = (selectedConjunction && currentConjunctions.find(c => c.id === selectedConjunction.id)) || currentConjunctions[0];
      onSelectConjunction(toSelect);
    }
  } catch (err) {
    console.error('Failed to reload conjunctions on weather change:', err);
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
    const weather = getIsStormSimulated() ? 'storm' : null;
    const [orbitPoints, conjunctions] = await Promise.all([
      getOrbit(noradId, 100),
      getConjunctions(noradId, 72, weather)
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
  updateBurnPanelForConjunction(conj, currentOrbitBaseIso);
}

/**
 * Toggle demo scenario mode
 */
async function toggleDemoMode() {
  isDemoMode = !isDemoMode;
  if (demoTag) demoTag.style.display = isDemoMode ? 'inline-block' : 'none';
  if (demoBtn) {
    if (isDemoMode) {
      demoBtn.classList.add('active');
      demoBtn.textContent = 'Exit Demo';
    } else {
      demoBtn.classList.remove('active');
      demoBtn.textContent = 'Demo Mode';
    }
  }

  if (isDemoMode) {
    summaryText.innerHTML = `<strong>Demo Scenario:</strong> High-risk collision scenario loaded.`;
    showConjunctionsSkeleton();
    try {
      const demoConjunctions = await getDemo();
      currentConjunctions = demoConjunctions || [];
      conjunctionsTitle.textContent = `Conjunctions (${currentConjunctions.length})`;
      renderConjunctions(
        currentConjunctions,
        conjunctionsList,
        onSelectConjunction,
        null,
        currentOrbitBaseIso
      );
      if (currentConjunctions.length > 0) {
        onSelectConjunction(currentConjunctions[0]);
      }
    } catch (err) {
      console.error('Failed to load demo scenario:', err);
    }
  } else {
    await switchSatellite(currentNorad, currentSatName);
  }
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

// Start application on load
window.addEventListener('DOMContentLoaded', init);
