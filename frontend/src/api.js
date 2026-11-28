// frontend/src/api.js
// Kessler Guard API client (real backend by default, with timeout wrapper and mock fallback)

import mockOrbit from '../../backend/mock/orbit.json' with { type: 'json' };
import mockSatellites from '../../backend/mock/satellites.json' with { type: 'json' };
import mockConjunctions from '../../backend/mock/conjunctions.json' with { type: 'json' };
import mockBurn from '../../backend/mock/burn.json' with { type: 'json' };
import mockDemo from '../../backend/mock/demo.json' with { type: 'json' };

const env = (typeof import.meta !== 'undefined' && import.meta.env) ? import.meta.env : {};

export const BASE_URL = env.VITE_API_BASE_URL || 'http://localhost:8000';
export let USE_MOCK = env.VITE_USE_MOCK === 'true';

export function setUseMock(value) {
  USE_MOCK = Boolean(value);
}

function showErrorBanner(message) {
  if (typeof document === 'undefined') return;
  const banner = document.getElementById('apiErrorBanner');
  const text = document.getElementById('apiErrorText');
  const dismiss = document.getElementById('apiErrorDismiss');
  if (banner && text) {
    text.textContent = message;
    banner.style.display = 'flex';
  }
  if (dismiss && !dismiss.dataset.bound) {
    dismiss.dataset.bound = '1';
    dismiss.addEventListener('click', () => {
      if (banner) banner.style.display = 'none';
    });
  }
}

function clearErrorBanner() {
  if (typeof document === 'undefined') return;
  const banner = document.getElementById('apiErrorBanner');
  if (banner) banner.style.display = 'none';
}

/**
 * Fetch JSON with AbortController timeout and friendly error banner
 */
export async function fetchJson(path, options = {}, timeoutMs = 15000) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const res = await fetch(`${BASE_URL}${path}`, {
      mode: 'cors',
      ...options,
      signal: controller.signal,
    });
    if (!res.ok) {
      const detail = await res.text().catch(() => '');
      throw new Error(`HTTP ${res.status}${detail ? `: ${detail}` : ''}`);
    }
    clearErrorBanner();
    return await res.json();
  } catch (err) {
    const isTimeout = err && err.name === 'AbortError';
    const msg = isTimeout
      ? `Request timed out (${Math.round(timeoutMs / 1000)}s) reaching ${BASE_URL}${path}.`
      : `Unable to reach backend at ${BASE_URL} (${err.message || 'network error'}).`;
    showErrorBanner(msg);
    throw err;
  } finally {
    clearTimeout(timer);
  }
}

export async function getSatellites() {
  if (USE_MOCK) return mockSatellites;
  try {
    return await fetchJson('/satellites', {}, 15000);
  } catch (err) {
    console.warn('API error, falling back to mock satellites:', err);
    return mockSatellites;
  }
}

export async function getOrbit(noradId, minutes = 100) {
  if (USE_MOCK) return mockOrbit;
  try {
    return await fetchJson(`/orbit/${noradId}?minutes=${minutes}`, {}, 15000);
  } catch (err) {
    console.warn('API error, falling back to mock orbit:', err);
    return mockOrbit;
  }
}

export async function getConjunctions(noradId, hours = 72, weather = null) {
  const weatherParam = weather ? `&weather=${encodeURIComponent(weather)}` : '';
  if (!USE_MOCK) {
    return await fetchJson(`/conjunctions?norad_id=${noradId}&hours=${hours}${weatherParam}`, {}, 120000);
  }
  if (weather === 'storm') {
    return mockConjunctions.map((conj) => (
      conj.level === 'WATCH'
        ? { ...conj, previous_level: 'WATCH', level: 'HIGH', pc: 0.00021, escalated: true }
        : conj
    ));
  }
  return mockConjunctions;
}

export async function getSpaceWeather(simulate = null) {
  const queryParam = simulate ? `?simulate=${encodeURIComponent(simulate)}` : '';
  if (!USE_MOCK) {
    return await fetchJson(`/spaceweather${queryParam}`, {}, 10000);
  }
  if (simulate === 'storm') {
    return { status: 'STORM', kp: 8.0, f107: 220.0, drag_factor: 2.9, source: 'simulated' };
  }
  return { status: 'QUIET', kp: 2.0, f107: 150.0, drag_factor: 1.3, source: 'cached' };
}

export async function getDemo(weather = null) {
  const queryParam = weather ? `?weather=${encodeURIComponent(weather)}` : '';
  if (USE_MOCK) return mockDemo;
  try {
    return await fetchJson(`/demo${queryParam}`, {}, 15000);
  } catch (err) {
    console.warn('API error, falling back to mock demo:', err);
    return mockDemo;
  }
}

export async function planBurn(conjunctionId) {
  if (conjunctionId === 'TRIGGER_TEST_ERROR') {
    await new Promise(r => setTimeout(r, 400));
    throw new Error('Thruster Telemetry Error: Failed to compute collision avoidance burn trajectory.');
  }
  if (!USE_MOCK) {
    return await fetchJson(
      '/burn',
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ conjunction_id: conjunctionId }),
      },
      20000
    );
  }
  await new Promise(r => setTimeout(r, 450));
  return { ...mockBurn, conjunction_id: conjunctionId };
}
