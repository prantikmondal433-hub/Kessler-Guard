// frontend/src/api.js
// Kessler Guard API client with mock fallback

import mockOrbit from '../../backend/mock/orbit.json' with { type: 'json' };
import mockSatellites from '../../backend/mock/satellites.json' with { type: 'json' };
import mockConjunctions from '../../backend/mock/conjunctions.json' with { type: 'json' };
import mockBurn from '../../backend/mock/burn.json' with { type: 'json' };
import mockDemo from '../../backend/mock/demo.json' with { type: 'json' };

export const BASE_URL = 'http://localhost:8000';
export let USE_MOCK = true;

export function setUseMock(value) {
  USE_MOCK = Boolean(value);
}

/**
 * Fetch list of satellites for dropdown
 */
export async function getSatellites() {
  if (USE_MOCK) {
    return mockSatellites;
  }
  try {
    const res = await fetch(`${BASE_URL}/satellites`);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    return await res.json();
  } catch (err) {
    console.warn('API error, falling back to mock satellites:', err);
    return mockSatellites;
  }
}

/**
 * Fetch orbit track for satellite (returns array of {t_iso, lat, lon, alt_km})
 */
export async function getOrbit(noradId, minutes = 100) {
  if (USE_MOCK) {
    return mockOrbit;
  }
  try {
    const res = await fetch(`${BASE_URL}/orbit/${noradId}?minutes=${minutes}`);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    return await res.json();
  } catch (err) {
    console.warn('API error, falling back to mock orbit:', err);
    return mockOrbit;
  }
}

/**
 * Fetch conjunctions for satellite within hours window
 */
export async function getConjunctions(noradId, hours = 72) {
  if (USE_MOCK) {
    return mockConjunctions;
  }
  try {
    const res = await fetch(`${BASE_URL}/conjunctions?norad_id=${noradId}&hours=${hours}`);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    return await res.json();
  } catch (err) {
    console.warn('API error, falling back to mock conjunctions:', err);
    return mockConjunctions;
  }
}

/**
 * Fetch seeded demo scenario
 */
export async function getDemo() {
  if (USE_MOCK) {
    return mockDemo;
  }
  try {
    const res = await fetch(`${BASE_URL}/demo`);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    return await res.json();
  } catch (err) {
    console.warn('API error, falling back to mock demo:', err);
    return mockDemo;
  }
}

/**
 * Plan avoidance burn
 * Calls POST /burn with the selected conjunction ID.
 */
export async function planBurn(conjunctionId) {
  if (conjunctionId === 'TRIGGER_TEST_ERROR') {
    await new Promise(r => setTimeout(r, 400));
    throw new Error('Thruster Telemetry Error: Failed to compute collision avoidance burn trajectory.');
  }

  // If not using mock, call the real API and surface any errors
  if (!USE_MOCK) {
    const res = await fetch(`${BASE_URL}/burn`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ conjunction_id: conjunctionId })
    });
    if (!res.ok) {
      const errText = await res.text().catch(() => '');
      throw new Error(`HTTP ${res.status}: ${errText || res.statusText || 'Burn planning failed'}`);
    }
    return await res.json();
  }

  // When USE_MOCK is true, check if backend is running live first
  try {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 1200);
    const res = await fetch(`${BASE_URL}/burn`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ conjunction_id: conjunctionId }),
      signal: controller.signal
    });
    clearTimeout(timer);
    if (res.ok) {
      return await res.json();
    }
  } catch (_) {
    // Backend offline, fallback to mock data below
  }

  // Realistic latency simulation for loading state
  await new Promise(r => setTimeout(r, 450));
  return {
    ...mockBurn,
    conjunction_id: conjunctionId
  };
}
