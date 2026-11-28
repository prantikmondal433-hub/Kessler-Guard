// frontend/src/main.js
// Kessler Guard Mission Control Main Entrypoint

import { initGlobe, drawOrbit, showEncounter } from './globe.js';
import { getSatellites, getOrbit, getConjunctions, getDemo, planBurn } from './api.js';

let currentNorad = 25544; // Default: ISS (ZARYA)
let currentSatName = 'ISS (ZARYA)';
let satellitesList = [];

// Elements
const satSelect = document.getElementById('satSelect');
const globeCaption = document.getElementById('globeCaption');
const summaryText = document.getElementById('summaryText');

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

    // 3. Load initial orbit track for default satellite
    await switchSatellite(currentNorad, currentSatName);

    // Initial summary text
    summaryText.innerHTML = `<strong>Active Track:</strong> ${currentSatName} (NORAD ${currentNorad}) — 100-min orbit visualized.`;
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
 * Switch selected satellite, load orbit, and draw on globe
 */
async function switchSatellite(noradId, name) {
  currentNorad = noradId;
  currentSatName = name;
  if (globeCaption) {
    globeCaption.textContent = `3D CesiumJS Orbit Viewport — ${name} (NORAD ${noradId})`;
  }

  summaryText.innerHTML = `<strong>Tracking:</strong> Loading orbit trajectory for ${name}...`;

  try {
    const orbitPoints = await getOrbit(noradId, 100);
    drawOrbit(orbitPoints, name);
    summaryText.innerHTML = `<strong>Tracking:</strong> ${name} (NORAD ${noradId}) — 100-min orbit track loaded (${orbitPoints.length} points).`;
  } catch (err) {
    console.error('Failed to load orbit:', err);
    summaryText.innerHTML = `<strong style="color: var(--risk-watch);">Warning:</strong> Could not load orbit for ${name}.`;
  }
}

// Start application
window.addEventListener('DOMContentLoaded', init);
