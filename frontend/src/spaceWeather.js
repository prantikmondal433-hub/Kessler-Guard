// frontend/src/spaceWeather.js
// Space Weather telemetry chip and solar storm simulation controller

import { getSpaceWeather } from './api.js';

let isStormSimulated = false;
let currentWeather = null;
let onWeatherChangeListener = null;

// DOM Elements cache
let dom = null;

function getDom() {
  if (!dom) {
    dom = {
      chip: document.getElementById('spaceWeatherChip'),
      statusText: document.getElementById('weatherStatusText'),
      metricsText: document.getElementById('weatherMetricsText'),
      simulatedTag: document.getElementById('weatherSimulatedTag'),
      simulateBtn: document.getElementById('simulateStormBtn'),
      tooltipText: document.getElementById('weatherTooltipText')
    };
  }
  return dom;
}

/**
 * Initialize Space Weather Chip and toggle listener
 * @param {Function} [onWeatherChange] - Callback with weather condition string ('storm' | null)
 */
export async function initSpaceWeather(onWeatherChange = null) {
  onWeatherChangeListener = onWeatherChange;
  const elements = getDom();

  if (elements.simulateBtn) {
    elements.simulateBtn.addEventListener('click', toggleSolarStormSimulation);
  }

  // Initial fetch
  await refreshSpaceWeather();
}

/**
 * Refresh space weather from API
 */
export async function refreshSpaceWeather() {
  const elements = getDom();
  const simulateParam = isStormSimulated ? 'storm' : null;

  try {
    const data = await getSpaceWeather(simulateParam);
    currentWeather = data;
    renderSpaceWeather(data);
  } catch (err) {
    console.warn('Failed to load space weather:', err);
    // Render fallback quiet state
    renderSpaceWeather({
      status: 'QUIET',
      kp: 1.7,
      f107: 132.0,
      simulated: false,
      description: 'Solar activity heats the upper atmosphere, which increases drag and makes orbit predictions less certain.'
    });
  }
}

/**
 * Toggle solar storm simulation mode
 */
export async function toggleSolarStormSimulation() {
  isStormSimulated = !isStormSimulated;
  const elements = getDom();

  if (elements.simulateBtn) {
    if (isStormSimulated) {
      elements.simulateBtn.classList.add('active');
      elements.simulateBtn.textContent = 'Reset solar storm';
    } else {
      elements.simulateBtn.classList.remove('active');
      elements.simulateBtn.textContent = 'Simulate solar storm';
    }
  }

  // Refresh space weather telemetry (calls /spaceweather?simulate=storm or /spaceweather)
  await refreshSpaceWeather();

  // Notify parent listener to reload conjunctions with ?weather=storm
  if (onWeatherChangeListener) {
    onWeatherChangeListener(isStormSimulated ? 'storm' : null);
  }
}

/**
 * Render space weather data in the chip
 * @param {Object} data
 */
export function renderSpaceWeather(data) {
  const elements = getDom();
  if (!elements.chip) return;

  const status = (data.status || 'QUIET').toUpperCase();
  const kp = typeof data.kp === 'number' ? data.kp.toFixed(1) : data.kp;
  const f107 = typeof data.f107 === 'number' ? Math.round(data.f107) : data.f107;
  const isSim = Boolean(data.simulated || isStormSimulated);

  // Status text: "Space weather: QUIET / ACTIVE / STORM"
  if (elements.statusText) {
    elements.statusText.textContent = `Space weather: ${status}`;
  }

  // Small mono text: Kp and F10.7
  if (elements.metricsText) {
    elements.metricsText.textContent = `Kp ${kp} · F10.7 ${f107}`;
  }

  // Update status classes: quiet (green), active (amber), storm (red)
  elements.chip.classList.remove('quiet', 'active', 'storm');
  if (status === 'STORM') {
    elements.chip.classList.add('storm');
  } else if (status === 'ACTIVE') {
    elements.chip.classList.add('active');
  } else {
    elements.chip.classList.add('quiet');
  }

  // Visible SIMULATED tag
  if (elements.simulatedTag) {
    elements.simulatedTag.style.display = isSim ? 'inline-block' : 'none';
  }

  // Tooltip
  const tooltip = data.description ||
    'Solar activity heats the upper atmosphere, which increases drag and makes orbit predictions less certain.';
  elements.chip.setAttribute('title', tooltip);
  if (elements.tooltipText) {
    elements.tooltipText.textContent = tooltip;
  }
}

/**
 * Get current simulation status
 * @returns {boolean}
 */
export function getIsStormSimulated() {
  return isStormSimulated;
}

/**
 * Get current weather state
 * @returns {Object|null}
 */
export function getCurrentWeather() {
  return currentWeather;
}
