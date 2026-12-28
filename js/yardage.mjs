/** Dependency-free bulk material volume, weight, packaging and cost estimates. */
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

export const FT3_PER_YD3 = 27;
export const M3_PER_FT3 = 0.028316846592;
export const LB_PER_US_SHORT_TON = 2000;
export const LB_PER_METRIC_TON = 2204.62262185;
const FEET_PER_UNIT = { ft: 1, in: 1 / 12, yd: 3, m: 1 / 0.3048 };
const DATA_PATH = new URL('../data/material_densities.json', import.meta.url);

function number(value, name, positive = false) {
  if (typeof value !== 'number' || !Number.isFinite(value)) throw new Error(`${name} must be a finite number`);
  if (positive ? value <= 0 : value < 0) throw new Error(`${name} must be ${positive ? 'positive' : 'nonnegative'}`);
  return value;
}

function feet(value, unit, name) {
  number(value, name);
  if (!Object.hasOwn(FEET_PER_UNIT, unit)) throw new Error(`${name}_unit must be one of ft, in, yd, m`);
  return value * FEET_PER_UNIT[unit];
}

function ceilCount(quantity) {
  // Ignore only floating-point noise at exact whole-package boundaries.
  return quantity === 0 ? 0 : Math.ceil(quantity - 8 * Number.EPSILON * Math.max(1, quantity));
}

export function calc_volume(length, width, depth, {
  length_unit = 'ft', width_unit = 'ft', depth_unit = 'in',
} = {}) {
  const cubic_feet = feet(length, length_unit, 'length') * feet(width, width_unit, 'width') * feet(depth, depth_unit, 'depth');
  return { cubic_feet, cubic_yards: cubic_feet / FT3_PER_YD3, cubic_meters: cubic_feet * M3_PER_FT3 };
}

/** Allowance is additive; counts round up; all other intermediate results remain unrounded. */
export function calc_material_order(length, width, depth, {
  material = 'cubic-yard', variant = null, length_unit = 'ft', width_unit = 'ft', depth_unit = 'in',
  waste_pct = null, compaction_pct = null, density_lb_ft3 = null,
  price_per_unit = null, price_basis = 'cubic_yard', bag_label = null,
} = {}) {
  const data = JSON.parse(readFileSync(DATA_PATH, 'utf8'));
  let matches = data.materials.filter(row => row.material === material);
  if (!matches.length) throw new Error(`unknown material: ${material}`);
  if (variant !== null) {
    matches = matches.filter(row => row.variant === variant);
    if (!matches.length) throw new Error(`unknown variant for ${material}: ${variant}`);
  }
  const selected = matches[0];
  const density = density_lb_ft3 === null ? selected.density_lb_ft3 : density_lb_ft3;
  number(density, 'density_lb_ft3', true);
  const defaultAllowance = selected.default_allowance_pct;
  const waste = waste_pct === null ? (material === 'fill-dirt' ? 0 : defaultAllowance) : waste_pct;
  const compaction = compaction_pct === null ? (material === 'fill-dirt' ? defaultAllowance : 0) : compaction_pct;
  number(waste, 'waste_pct');
  number(compaction, 'compaction_pct');
  const net = calc_volume(length, width, depth, { length_unit, width_unit, depth_unit });
  const cubic_feet = net.cubic_feet * (1 + (waste + compaction) / 100);
  const cubic_yards = cubic_feet / FT3_PER_YD3;
  const pounds = cubic_feet * density;
  const us_short_tons = pounds / LB_PER_US_SHORT_TON;
  const metric_tons = pounds / LB_PER_METRIC_TON;
  const bags = Object.fromEntries(selected.bags.map(bag => [bag.label,
    ceilCount((bag.basis === 'volume_ft3' ? cubic_feet : pounds) / bag.size)]));
  const truckloads = Object.fromEntries(Object.entries(data.truck_capacities_yd3).map(([name, capacity]) =>
    [name, ceilCount(cubic_yards / capacity)]));
  if (price_per_unit !== null) number(price_per_unit, 'price_per_unit');
  const prices = { cubic_yard: cubic_yards, us_short_ton: us_short_tons, metric_ton: metric_tons };
  let quantity;
  if (price_basis === 'bag') {
    if (!Object.hasOwn(bags, bag_label)) throw new Error('bag_label must match an available bag for bag pricing');
    quantity = bags[bag_label];
  } else if (Object.hasOwn(prices, price_basis)) quantity = prices[price_basis];
  else throw new Error('price_basis must be cubic_yard, us_short_ton, metric_ton or bag');
  return { material, variant: selected.variant, density_lb_ft3: density, waste_pct: waste,
    compaction_pct: compaction, net, order: { cubic_feet, cubic_yards, cubic_meters: cubic_feet * M3_PER_FT3 },
    pounds, us_short_tons, metric_tons, bags, truckloads,
    cost_estimate: price_per_unit === null ? null : quantity * price_per_unit, price_basis };
}

if (process.argv[1] && fileURLToPath(import.meta.url) === fileURLToPath(new URL(`file://${process.argv[1]}`))) {
  const args = process.argv.slice(2);
  if (args.length < 3 || args.includes('--help')) {
    console.log('Usage: node js/yardage.mjs LENGTH WIDTH DEPTH [--material NAME] [--variant NAME] [--depth-unit in|ft|yd|m] [--length-unit ...] [--width-unit ...] [--waste-pct N] [--compaction-pct N] [--density-lb-ft3 N] [--price-per-unit N] [--price-basis cubic_yard|us_short_ton|metric_ton|bag] [--bag-label LABEL]');
    process.exit(args.includes('--help') ? 0 : 2);
  }
  try {
    const dimensions = args.slice(0, 3).map(Number);
    const options = {};
    const numeric = new Set(['waste_pct', 'compaction_pct', 'density_lb_ft3', 'price_per_unit']);
    for (let i = 3; i < args.length; i += 2) {
      if (!args[i].startsWith('--') || i + 1 >= args.length) throw new Error('expected --option value pairs');
      const key = args[i].slice(2).replaceAll('-', '_');
      if (!['material', 'variant', 'length_unit', 'width_unit', 'depth_unit', 'waste_pct',
        'compaction_pct', 'density_lb_ft3', 'price_per_unit', 'price_basis', 'bag_label'].includes(key)) throw new Error(`unknown option: ${key}`);
      options[key] = numeric.has(key) ? Number(args[i + 1]) : args[i + 1];
    }
    console.log(JSON.stringify(calc_material_order(...dimensions, options), null, 2));
  } catch (error) {
    console.error(error.message);
    process.exitCode = 2;
  }
}
