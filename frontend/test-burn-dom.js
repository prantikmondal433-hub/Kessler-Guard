// Test DOM states and transitions for burnPanel
import assert from 'node:assert';
import fs from 'node:fs';
import path from 'node:path';

// 1. Verify index.html contains all required elements and exact strings
const htmlPath = path.resolve('index.html');
const htmlContent = fs.readFileSync(htmlPath, 'utf-8');

console.log('--- Verifying index.html contents ---');
assert(htmlContent.includes('Plan avoidance burn'), 'HTML must have button "Plan avoidance burn"');
assert(htmlContent.includes('Re-screen: no new conjunction'), 'HTML must have badge text "Re-screen: no new conjunction"');
assert(htmlContent.includes('Estimated. Decision support only.'), 'HTML must have label "Estimated. Decision support only."');
assert(htmlContent.includes('id="statDv"'), 'HTML must have id="statDv"');
assert(htmlContent.includes('id="statFuel"'), 'HTML must have id="statFuel"');
assert(htmlContent.includes('id="pcBarBeforeFill"'), 'HTML must have id="pcBarBeforeFill"');
assert(htmlContent.includes('id="pcBarAfterFill"'), 'HTML must have id="pcBarAfterFill"');
assert(htmlContent.includes('id="burnLoadingState"'), 'HTML must have id="burnLoadingState"');
assert(htmlContent.includes('id="burnErrorState"'), 'HTML must have id="burnErrorState"');
assert(htmlContent.includes('id="rescreenAmberSection"'), 'HTML must have id="rescreenAmberSection"');
console.log('✓ index.html structure verified');

// 2. Mock minimal DOM to test burnPanel functions
class MockElement {
  constructor(id = '') {
    this.id = id;
    this.style = {};
    this.classList = new Set();
    this.textContent = '';
    this.innerHTML = '';
    this.disabled = false;
    this.attributes = {};
    this.children = [];
    this.listeners = {};
  }
  setAttribute(k, v) { this.attributes[k] = v; }
  removeAttribute(k) { delete this.attributes[k]; }
  getAttribute(k) { return this.attributes[k]; }
  addEventListener(evt, fn) { this.listeners[evt] = fn; }
  appendChild(child) { this.children.push(child); }
  click() { if (this.listeners['click']) this.listeners['click'](); }
}

const elements = {
  burnPanel: new MockElement('burnPanel'),
  planBurnBtn: new MockElement('planBurnBtn'),
  burnLoadingState: new MockElement('burnLoadingState'),
  burnErrorState: new MockElement('burnErrorState'),
  burnErrorMessage: new MockElement('burnErrorMessage'),
  burnRetryBtn: new MockElement('burnRetryBtn'),
  burnStatusBadge: new MockElement('burnStatusBadge'),
  statDv: new MockElement('statDv'),
  statFuel: new MockElement('statFuel'),
  pcBeforeVal: new MockElement('pcBeforeVal'),
  pcAfterVal: new MockElement('pcAfterVal'),
  pcBarBeforeFill: new MockElement('pcBarBeforeFill'),
  pcBarAfterFill: new MockElement('pcBarAfterFill'),
  riskReductionPill: new MockElement('riskReductionPill'),
  rescreenBadge: new MockElement('rescreenBadge'),
  rescreenAmberSection: new MockElement('rescreenAmberSection'),
  rescreenCountBadge: new MockElement('rescreenCountBadge'),
  rescreenList: new MockElement('rescreenList'),
};

global.document = {
  getElementById: (id) => elements[id] || new MockElement(id),
  createElement: (tag) => new MockElement(tag),
};
global.requestAnimationFrame = (fn) => fn();
global.setTimeout = (fn) => fn();

const {
  initBurnPanel,
  resetBurnPanel,
  updateBurnPanelForConjunction,
  renderBurnSuccess,
  renderBurnError,
} = await import('./src/burnPanel.js');

console.log('--- Testing burnPanel DOM functions ---');

initBurnPanel();

// Test initial reset
resetBurnPanel();
assert.strictEqual(elements.planBurnBtn.disabled, true);
assert.strictEqual(elements.statDv.textContent, '--');
assert.strictEqual(elements.statFuel.textContent, '--');
assert.strictEqual(elements.rescreenBadge.style.display, 'none');
console.log('✓ resetBurnPanel resets controls');

// Test selecting a conjunction
const mockConj = {
  id: 'conj-123',
  sat_a: { norad: 25544, name: 'ISS' },
  sat_b: { norad: 49114, name: 'DEBRIS-TEST' },
  miss_km: 0.42,
  pc: 0.00032,
  explain: 'Close approach alert',
};
updateBurnPanelForConjunction(mockConj);
assert.strictEqual(elements.planBurnBtn.disabled, false);
assert.strictEqual(elements.planBurnBtn.getAttribute('data-id'), 'conj-123');
assert(elements.pcBeforeVal.textContent.includes('3.2e-4'));
console.log('✓ updateBurnPanelForConjunction enables plan button and sets initial Pc');

// Test renderBurnSuccess with NO secondary conjunctions (green badge)
const mockResultClean = {
  conjunction_id: 'conj-123',
  dv_ms: 0.42,
  direction: 'along-track',
  burn_time_iso: '2026-11-29T16:00:00Z',
  fuel_g: 2.9,
  pc_before: 0.00032,
  pc_after: 0.00000041,
  new_conjunctions: []
};
renderBurnSuccess(mockResultClean);
assert(elements.statDv.innerHTML.includes('0.42'));
assert(elements.statDv.innerHTML.includes('m/s'));
assert(elements.statFuel.innerHTML.includes('2.9'));
assert(elements.statFuel.innerHTML.includes('g'));
assert.strictEqual(elements.rescreenBadge.textContent, 'Re-screen: no new conjunction');
assert.strictEqual(elements.rescreenBadge.style.display, 'block');
assert.strictEqual(elements.rescreenAmberSection.style.display, 'none');
assert(elements.pcBarBeforeFill.style.width !== '0%');
assert(elements.pcBarAfterFill.style.width !== '0%');
console.log('✓ renderBurnSuccess clean re-screen displays green badge: "Re-screen: no new conjunction"');

// Test renderBurnSuccess with secondary conjunctions (amber list)
const mockResultWithAmber = {
  conjunction_id: 'conj-123',
  dv_ms: 0.85,
  direction: 'along-track',
  burn_time_iso: '2026-11-29T16:00:00Z',
  fuel_g: 5.6,
  pc_before: 0.001,
  pc_after: 0.00002,
  new_conjunctions: [
    {
      id: 'conj-new-1',
      sat_a: { norad: 25544, name: 'ISS' },
      sat_b: { norad: 99999, name: 'COSMOS DEBRIS' },
      miss_km: 1.45,
      pc: 0.00005,
      explain: 'Secondary close approach after burn maneuver'
    }
  ]
};
renderBurnSuccess(mockResultWithAmber);
assert.strictEqual(elements.rescreenBadge.style.display, 'none', 'Green badge should be hidden');
assert.strictEqual(elements.rescreenAmberSection.style.display, 'flex', 'Amber section should be displayed');
assert.strictEqual(elements.rescreenList.children.length, 1, 'Amber list should contain 1 new conjunction');
assert(elements.rescreenList.children[0].innerHTML.includes('COSMOS DEBRIS'));
console.log('✓ renderBurnSuccess with secondary conjunctions displays amber list');

// Test renderBurnError
renderBurnError('Thruster valve fault');
assert.strictEqual(elements.burnErrorState.style.display, 'flex');
assert.strictEqual(elements.burnErrorMessage.textContent, 'Thruster valve fault');
assert.strictEqual(elements.planBurnBtn.disabled, false);
console.log('✓ renderBurnError displays error state and keeps retry enabled');

console.log('All burn panel DOM and state tests passed!');
