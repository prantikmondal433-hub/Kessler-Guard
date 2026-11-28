// Test Fuel efficiency section and expandable "How we estimated this" drawer
import assert from 'node:assert';
import fs from 'node:fs';
import path from 'node:path';

// 1. Verify index.html contains all required strings and markup
const htmlPath = path.resolve('index.html');
const htmlContent = fs.readFileSync(htmlPath, 'utf-8');

console.log('--- Verifying index.html markup for fuel efficiency and drawer ---');
assert(htmlContent.includes('Fuel Efficiency'), 'HTML must include "Fuel Efficiency"');
assert(htmlContent.includes('Burn T - 18 h'), 'HTML must include "Burn T - 18 h" placeholder/badge');
assert(htmlContent.includes('Our plan'), 'HTML must include "Our plan"');
assert(htmlContent.includes('Last-minute burn'), 'HTML must include "Last-minute burn"');
assert(htmlContent.includes('less fuel'), 'HTML must include "less fuel"');

const conjJsPath = path.resolve('src/conjunctions.js');
const conjJsContent = fs.readFileSync(conjJsPath, 'utf-8');
assert(conjJsContent.includes('Estimated from public TLE data; assumptions are shown, not hidden.'),
  'conjunctions.js must include the exact disclaimer line: "Estimated from public TLE data; assumptions are shown, not hidden."');
assert(htmlContent.includes('id="fuelEfficiencySection"'), 'HTML must include id="fuelEfficiencySection"');
assert(htmlContent.includes('id="fuelGLarge"'), 'HTML must include id="fuelGLarge"');
assert(htmlContent.includes('id="fuelSavingsBadge"'), 'HTML must include id="fuelSavingsBadge"');
assert(htmlContent.includes('id="burnLeadBadge"'), 'HTML must include id="burnLeadBadge"');
assert(htmlContent.includes('id="propulsionTypeVal"'), 'HTML must include id="propulsionTypeVal"');
assert(htmlContent.includes('id="fuelBarOurPlan"'), 'HTML must include id="fuelBarOurPlan"');
assert(htmlContent.includes('id="fuelBarNaive"'), 'HTML must include id="fuelBarNaive"');
assert(htmlContent.includes('id="alternativesList"'), 'HTML must include id="alternativesList"');
console.log('✓ index.html markup verified');

// 2. Setup mock DOM
class MockClassList {
  constructor() { this.classes = new Set(); }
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
    this.disabled = false;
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
  querySelector(sel) {
    if (sel === '.btn-drawer-toggle') return this._btnToggle || (this._btnToggle = new MockElement('btn-toggle'));
    if (sel === '.estimation-drawer') return this._drawer || (this._drawer = new MockElement('drawer'));
    return null;
  }
  querySelectorAll() { return []; }
  click() { if (this.listeners['click']) this.listeners['click']({ stopPropagation: () => {} }); }
}

const domElements = {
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
  fuelEfficiencySection: new MockElement('fuelEfficiencySection'),
  burnLeadBadge: new MockElement('burnLeadBadge'),
  fuelGLarge: new MockElement('fuelGLarge'),
  fuelSavingsBadge: new MockElement('fuelSavingsBadge'),
  propulsionTypeVal: new MockElement('propulsionTypeVal'),
  fuelOurPlanVal: new MockElement('fuelOurPlanVal'),
  fuelBarOurPlan: new MockElement('fuelBarOurPlan'),
  fuelNaiveVal: new MockElement('fuelNaiveVal'),
  fuelBarNaive: new MockElement('fuelBarNaive'),
  alternativesList: new MockElement('alternativesList')
};

global.document = {
  getElementById: (id) => domElements[id] || new MockElement(id),
  createElement: (tag) => new MockElement(tag)
};
global.requestAnimationFrame = (fn) => fn();
global.setTimeout = (fn) => fn();

// 3. Test conjunction card expandable drawer
const { renderConjunctions } = await import('./src/conjunctions.js');
const { getConjunctions, planBurn } = await import('./src/api.js');
const { renderBurnSuccess, resetBurnPanel } = await import('./src/burnPanel.js');

console.log('--- Testing conjunction card expandable drawer ---');
const conjunctions = await getConjunctions(25544, 72);
const container = new MockElement('cards-container');
renderConjunctions(conjunctions, container);

assert(container.children.length > 0, 'Must render conjunction cards');
const firstCard = container.children[0];
assert(firstCard.innerHTML.includes('How we estimated this'), 'Card must have "How we estimated this" toggle');
assert(firstCard.innerHTML.includes('Position Uncertainty (1σ)'), 'Card must show 1σ uncertainty');
assert(firstCard.innerHTML.includes('0.28 km') || firstCard.innerHTML.includes('sigma'), 'Card must show sigma value');
assert(firstCard.innerHTML.includes('Estimated from public TLE data; assumptions are shown, not hidden.'),
  'Card must have exact disclaimer line: "Estimated from public TLE data; assumptions are shown, not hidden."');
console.log('✓ Expandable drawer properly rendered with sigma and exact disclaimer');

// 4. Test burn panel Fuel efficiency section
console.log('--- Testing burn panel Fuel efficiency section ---');
const burnPlan = await planBurn('conj-25544-49114');
renderBurnSuccess(burnPlan);

assert.strictEqual(domElements.fuelEfficiencySection.style.display, 'flex', 'Fuel efficiency section must be visible');
assert(domElements.fuelGLarge.innerHTML.includes('2.9'), 'fuel_g large must show 2.9');
assert(domElements.fuelOurPlanVal.textContent.includes('2.9'), 'Our plan fuel value must be 2.9 g');
assert(domElements.fuelNaiveVal.textContent.includes('14.5'), 'Last-minute burn fuel value must be 14.5 g');
assert(domElements.fuelSavingsBadge.textContent.includes('80% less fuel'), 'Savings badge must show "80% less fuel"');
assert.strictEqual(domElements.burnLeadBadge.textContent, 'Burn T - 18 h', 'Burn lead badge must show "Burn T - 18 h"');
assert(domElements.propulsionTypeVal.textContent.includes('Cold gas'), 'Propulsion type must be displayed');
assert(domElements.alternativesList.children.length >= 3, 'Must render alternatives rows');

const firstAlt = domElements.alternativesList.children[0];
assert(firstAlt.innerHTML.includes('T - 24 h'), 'Alternative row 1 must show lead time T - 24 h');
assert(firstAlt.innerHTML.includes('0.35 m/s'), 'Alternative row 1 must show delta-v');
assert(firstAlt.innerHTML.includes('2.4 g'), 'Alternative row 1 must show fuel mass');
console.log('✓ Fuel efficiency section, two-bar comparison, "80% less fuel", "Burn T - 18 h", and alternatives verified');

// 5. Test reset
resetBurnPanel();
assert.strictEqual(domElements.fuelEfficiencySection.style.display, 'none', 'Fuel efficiency section should hide on reset');
console.log('✓ resetBurnPanel resets fuel efficiency section');

console.log('\nAll Fuel Efficiency and Estimation Drawer tests PASSED!');
