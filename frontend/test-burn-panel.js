// Test script for Kessler Guard burn panel logic
import assert from 'node:assert';
import { formatPcCompact, calculateBarWidthPercent } from './src/burnPanel.js';

console.log('--- Testing burnPanel utility functions ---');

// Test formatPcCompact
assert.strictEqual(formatPcCompact(0.00032), '3.2e-4');
assert.strictEqual(formatPcCompact(0.00000041), '4.1e-7');
assert.strictEqual(formatPcCompact(0.05), '0.0500');
assert.strictEqual(formatPcCompact(0), '0');
assert.strictEqual(formatPcCompact(null), '--');
console.log('✓ formatPcCompact passed');

// Test calculateBarWidthPercent
const wHigh = calculateBarWidthPercent(0.01); // 1e-2 -> ~100%
const wMid = calculateBarWidthPercent(0.00032); // 3.2e-4 -> ~75%
const wLow = calculateBarWidthPercent(0.00000041); // 4.1e-7 -> ~27%
const wNeg = calculateBarWidthPercent(1e-9); // negligible -> ~4% (minimum bar width)

assert(wHigh >= 95 && wHigh <= 100, `Expected wHigh near 100, got ${wHigh}`);
assert(wMid >= 65 && wMid <= 85, `Expected wMid near 75, got ${wMid}`);
assert(wLow >= 20 && wLow <= 35, `Expected wLow near 27, got ${wLow}`);
assert(wNeg >= 4 && wNeg <= 10, `Expected wNeg near minimum 4, got ${wNeg}`);
assert(wMid > wLow, 'Mid risk bar should be wider than Low risk bar');
console.log(`✓ calculateBarWidthPercent passed: High=${wHigh}%, Mid=${wMid}%, Low=${wLow}%, Neg=${wNeg}%`);

console.log('All burnPanel unit tests passed successfully!');
