// Test Space Weather Chip and Solar Storm simulation functionality
import assert from 'node:assert';
import fs from 'node:fs';
import path from 'node:path';

// 1. Verify index.html contains required elements, labels, and exact tooltip
const htmlPath = path.resolve('index.html');
const htmlContent = fs.readFileSync(htmlPath, 'utf-8');

console.log('--- Verifying index.html space weather markup & tooltip ---');
const expectedTooltip = 'Solar activity heats the upper atmosphere, which increases drag and makes orbit predictions less certain.';
assert(htmlContent.includes(expectedTooltip), `HTML must contain exact tooltip: "${expectedTooltip}"`);
assert(htmlContent.includes('id="spaceWeatherChip"'), 'HTML must have id="spaceWeatherChip"');
assert(htmlContent.includes('id="weatherStatusText"'), 'HTML must have id="weatherStatusText"');
assert(htmlContent.includes('id="weatherMetricsText"'), 'HTML must have id="weatherMetricsText"');
assert(htmlContent.includes('id="weatherSimulatedTag"'), 'HTML must have id="weatherSimulatedTag"');
assert(htmlContent.includes('SIMULATED'), 'HTML must have visible "SIMULATED" text');
assert(htmlContent.includes('id="simulateStormBtn"'), 'HTML must have id="simulateStormBtn"');
assert(htmlContent.includes('Simulate solar storm'), 'HTML must have button text "Simulate solar storm"');
assert(htmlContent.includes('card.escalated'), 'HTML CSS must have .card.escalated animation');
assert(htmlContent.includes('stormEscalatePulse'), 'HTML CSS must define stormEscalatePulse keyframes');
console.log('✓ index.html space weather markup and CSS verified');

// 2. Test api.js space weather and conjunctions with weather
const { getSpaceWeather, getConjunctions } = await import('./src/api.js');

console.log('--- Testing api.js getSpaceWeather and weather filtering ---');
const quietWeather = await getSpaceWeather();
assert.strictEqual(quietWeather.status, 'QUIET');
assert.strictEqual(quietWeather.kp, 1.7);
assert.strictEqual(quietWeather.f107, 132.0);
assert.strictEqual(quietWeather.simulated, false);
assert(quietWeather.description.includes('Solar activity heats the upper atmosphere'));
console.log('✓ getSpaceWeather() returns QUIET with Kp 1.7 and F10.7 132');

const stormWeather = await getSpaceWeather('storm');
assert.strictEqual(stormWeather.status, 'STORM');
assert.strictEqual(stormWeather.kp, 7.8);
assert.strictEqual(stormWeather.f107, 248.5);
assert.strictEqual(stormWeather.simulated, true);
console.log('✓ getSpaceWeather("storm") returns STORM with Kp 7.8 and simulated: true');

// Normal conjunctions
const normalConjs = await getConjunctions(25544, 72);
const rocketNormal = normalConjs.find(c => c.id === 'conj-25544-39228');
assert.strictEqual(rocketNormal.level, 'WATCH');
assert.strictEqual(Boolean(rocketNormal.escalated), false);
console.log('✓ Normal weather conjunctions has ROCKET-BODY-02 at WATCH');

// Storm conjunctions
const stormConjs = await getConjunctions(25544, 72, 'storm');
const rocketStorm = stormConjs.find(c => c.id === 'conj-25544-39228');
assert.strictEqual(rocketStorm.level, 'HIGH', 'ROCKET-BODY-02 should escalate from WATCH to HIGH');
assert.strictEqual(rocketStorm.previous_level, 'WATCH');
assert.strictEqual(rocketStorm.escalated, true);
assert.strictEqual(rocketStorm.escalation_note, 'Escalated by solar storm');
console.log('✓ Storm conjunctions escalated ROCKET-BODY-02 from WATCH to HIGH with note "Escalated by solar storm"');

// 3. Test spaceWeather.js rendering & DOM interaction
class MockClassList {
  constructor() {
    this.classes = new Set();
  }
  add(c) { this.classes.add(c); }
  remove(c) { this.classes.delete(c); }
  contains(c) { return this.classes.has(c); }
}

class MockElement {
  constructor(id = '') {
    this.id = id;
    this.style = {};
    this._classList = new MockClassList();
    this.textContent = '';
    this.innerHTML = '';
    this.attributes = {};
    this.listeners = {};
    this.children = [];
  }
  get classList() { return this._classList; }
  get className() { return Array.from(this._classList.classes).join(' '); }
  set className(val) {
    this._classList.classes.clear();
    (val || '').split(/\s+/).filter(Boolean).forEach(c => this._classList.add(c));
  }
  setAttribute(k, v) { this.attributes[k] = v; }
  getAttribute(k) { return this.attributes[k]; }
  removeAttribute(k) { delete this.attributes[k]; }
  addEventListener(evt, fn) { this.listeners[evt] = fn; }
  appendChild(child) { this.children.push(child); }
  querySelector() { return null; }
  querySelectorAll() { return []; }
  click() { if (this.listeners['click']) this.listeners['click'](); }
}

const domElements = {
  spaceWeatherChip: new MockElement('spaceWeatherChip'),
  weatherStatusText: new MockElement('weatherStatusText'),
  weatherMetricsText: new MockElement('weatherMetricsText'),
  weatherSimulatedTag: new MockElement('weatherSimulatedTag'),
  simulateStormBtn: new MockElement('simulateStormBtn'),
  weatherTooltipText: new MockElement('weatherTooltipText')
};

global.document = {
  getElementById: (id) => domElements[id] || new MockElement(id),
  createElement: (tag) => new MockElement(tag)
};

const {
  initSpaceWeather,
  renderSpaceWeather,
  toggleSolarStormSimulation,
  getIsStormSimulated
} = await import('./src/spaceWeather.js');

console.log('--- Testing spaceWeather.js DOM controller ---');

// Test renderSpaceWeather QUIET
renderSpaceWeather(quietWeather);
assert(domElements.weatherStatusText.textContent.includes('Space weather: QUIET'));
assert(domElements.weatherMetricsText.textContent.includes('Kp 1.7 · F10.7 132'));
assert(domElements.spaceWeatherChip.classList.contains('quiet'));
assert(!domElements.spaceWeatherChip.classList.contains('storm'));
assert.strictEqual(domElements.weatherSimulatedTag.style.display, 'none');
assert.strictEqual(domElements.spaceWeatherChip.getAttribute('title'), expectedTooltip);
console.log('✓ renderSpaceWeather QUIET verified');

// Test renderSpaceWeather ACTIVE
renderSpaceWeather({ status: 'ACTIVE', kp: 4.5, f107: 175.0, simulated: false });
assert(domElements.weatherStatusText.textContent.includes('Space weather: ACTIVE'));
assert(domElements.weatherMetricsText.textContent.includes('Kp 4.5 · F10.7 175'));
assert(domElements.spaceWeatherChip.classList.contains('active'));
console.log('✓ renderSpaceWeather ACTIVE verified');

// Test renderSpaceWeather STORM
renderSpaceWeather(stormWeather);
assert(domElements.weatherStatusText.textContent.includes('Space weather: STORM'));
assert(domElements.weatherMetricsText.textContent.includes('Kp 7.8 · F10.7 249'));
assert(domElements.spaceWeatherChip.classList.contains('storm'));
assert.strictEqual(domElements.weatherSimulatedTag.style.display, 'inline-block');
console.log('✓ renderSpaceWeather STORM verified with visible SIMULATED tag');

// Test toggle
let weatherCallbackCondition = null;
await initSpaceWeather((cond) => { weatherCallbackCondition = cond; });
assert.strictEqual(getIsStormSimulated(), false);

// Toggle ON
await toggleSolarStormSimulation();
assert.strictEqual(getIsStormSimulated(), true);
assert.strictEqual(weatherCallbackCondition, 'storm');
assert(domElements.weatherStatusText.textContent.includes('Space weather: STORM'));
assert.strictEqual(domElements.weatherSimulatedTag.style.display, 'inline-block');
console.log('✓ toggleSolarStormSimulation toggles STORM mode and notifies callback');

// Toggle OFF
await toggleSolarStormSimulation();
assert.strictEqual(getIsStormSimulated(), false);
assert.strictEqual(weatherCallbackCondition, null);
assert(domElements.weatherStatusText.textContent.includes('Space weather: QUIET'));
assert.strictEqual(domElements.weatherSimulatedTag.style.display, 'none');
console.log('✓ toggleSolarStormSimulation toggles back to normal QUIET mode');

// 4. Test conjunctions card rendering with escalated note
const { renderConjunctions } = await import('./src/conjunctions.js');
const testContainer = new MockElement('container');
renderConjunctions(stormConjs, testContainer);

const escalatedCard = testContainer.children.find(c => c.attributes['data-id'] === 'conj-25544-39228');
assert(escalatedCard, 'Card for ROCKET-BODY-02 should be rendered');
assert(escalatedCard.classList.contains('escalated'), 'Card must have .escalated class');
assert(escalatedCard.classList.contains('high'), 'Card level must be high');
assert(escalatedCard.innerHTML.includes('Escalated by solar storm'), 'Card must display note "Escalated by solar storm"');
assert(escalatedCard.innerHTML.includes('WATCH → HIGH'), 'Card must show level transition (WATCH → HIGH)');
console.log('✓ Conjunction card render properly renders escalated card with note "Escalated by solar storm" and .escalated class');

console.log('\nAll Space Weather and Solar Storm simulation tests PASSED!');
