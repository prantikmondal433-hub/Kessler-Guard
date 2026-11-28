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
 * Supports atmospheric drag / solar storm weather filtering
 */
export async function getConjunctions(noradId, hours = 72, weather = null) {
  const weatherParam = weather ? `&weather=${encodeURIComponent(weather)}` : '';
  if (!USE_MOCK) {
    const res = await fetch(`${BASE_URL}/conjunctions?norad_id=${noradId}&hours=${hours}${weatherParam}`);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    return await res.json();
  }

  // Check if live backend responds
  try {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 800);
    const res = await fetch(`${BASE_URL}/conjunctions?norad_id=${noradId}&hours=${hours}${weatherParam}`, { signal: controller.signal });
    clearTimeout(timer);
    if (res.ok) {
      return await res.json();
    }
  } catch (_) {}

  // Mock data fallback:
  // If weather is 'storm', escalate risk of close approaches due to atmospheric heating & drag
  if (weather === 'storm') {
    return mockConjunctions.map((conj) => {
      // E.g., ROCKET-BODY-02 escalates from WATCH to HIGH
      if (conj.level === 'WATCH') {
        return {
          ...conj,
          previous_level: 'WATCH',
          level: 'HIGH',
          pc: 0.00021, // escalated Pc from 8e-6 to 2.1e-4 (~1 in 4,760)
          escalated: true,
          escalation_note: 'Escalated by solar storm',
          explain: `Atmospheric heating expanded orbit uncertainty envelope: ${conj.sat_b.name} escalated to HIGH risk.`
        };
      }
      if (conj.level === 'LOW') {
        return {
          ...conj,
          previous_level: 'LOW',
          level: 'WATCH',
          pc: 0.0000062,
          escalated: true,
          escalation_note: 'Escalated by solar storm',
          explain: `Solar storm drag perturbation: ${conj.sat_b.name} encounter upgraded to WATCH.`
        };
      }
      return {
        ...conj,
        pc: Math.min(0.002, conj.pc * 1.8),
        escalated: false
      };
    });
  }

  return mockConjunctions;
}

/**
 * Fetch space weather telemetry
 * @param {string|null} [simulate] - e.g. "storm"
 */
export async function getSpaceWeather(simulate = null) {
  const queryParam = simulate ? `?simulate=${encodeURIComponent(simulate)}` : '';
  if (!USE_MOCK) {
    const res = await fetch(`${BASE_URL}/spaceweather${queryParam}`);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    return await res.json();
  }

  // Attempt live backend first
  try {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 800);
    const res = await fetch(`${BASE_URL}/spaceweather${queryParam}`, { signal: controller.signal });
    clearTimeout(timer);
    if (res.ok) {
      return await res.json();
    }
  } catch (_) {}

  // Fallback mock fixture
  if (simulate === 'storm') {
    return {
      status: 'STORM',
      kp: 7.8,
      f107: 248.5,
      simulated: true,
      description: 'Solar activity heats the upper atmosphere, which increases drag and makes orbit predictions less certain.'
    };
  }

  return {
    status: 'QUIET',
    kp: 1.7,
    f107: 132.0,
    simulated: false,
    description: 'Solar activity heats the upper atmosphere, which increases drag and makes orbit predictions less certain.'
  };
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
