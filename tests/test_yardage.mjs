import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { calc_volume, calc_material_order, FT3_PER_YD3, M3_PER_FT3,
  LB_PER_US_SHORT_TON, LB_PER_METRIC_TON } from '../js/yardage.mjs';

const cases = JSON.parse(readFileSync(new URL('./cases.json', import.meta.url), 'utf8'));

test('exact NIST constants and independent dimension units', () => {
  assert.deepEqual([FT3_PER_YD3, M3_PER_FT3, LB_PER_US_SHORT_TON, LB_PER_METRIC_TON],
    [27, 0.028316846592, 2000, 2204.62262185]);
  for (const [unit, size] of [['ft', 3], ['in', 36], ['yd', 1], ['m', 0.9144]]) {
    assert.ok(Math.abs(calc_volume(size, size, size, {
      length_unit: unit, width_unit: unit, depth_unit: unit }).cubic_feet - 27) < 1e-12);
  }
});

for (const [index, sample] of cases.entries()) {
  test(`reference case ${index + 1}: ${sample.options.material}`, () => {
    const result = calc_material_order(...sample.dimensions, sample.options);
    const expected = sample.expected ?? {};
    for (const [key, value] of Object.entries({ net_feet: result.net.cubic_feet,
      order_yards: result.order.cubic_yards, pounds: result.pounds,
      us_short_tons: result.us_short_tons, single_axle: result.truckloads.single_axle })) {
      if (key in expected) assert.ok(Math.abs(value - expected[key]) < 1e-12, `${key}: ${value}`);
    }
    for (const [label, count] of Object.entries(expected.bags ?? {})) assert.equal(result.bags[label], count);
    assert.equal(result.metric_tons, result.pounds / LB_PER_METRIC_TON);
    assert.equal(result.truckloads.tandem_axle, Math.ceil(result.order.cubic_yards / 14));
  });
}

test('rejects invalid inputs and unsupported pricing', () => {
  for (const options of [{ material: 'unknown' }, { material: 'gravel', variant: 'unknown' },
    { waste_pct: -1 }, { compaction_pct: NaN }, { density_lb_ft3: 0 },
    { price_per_unit: -1 }, { price_basis: 'wrong' }, { price_basis: 'bag' }]) {
    assert.throws(() => calc_material_order(1, 1, 1, options));
  }
  assert.throws(() => calc_volume(-1, 2, 3));
  assert.throws(() => calc_volume(1, 2, 3, { depth_unit: 'cm' }));
});
