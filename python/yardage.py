"""Dependency-free bulk material volume, weight, packaging and cost estimates."""

import argparse
import json
import math
from pathlib import Path

FT3_PER_YD3 = 27
M3_PER_FT3 = 0.028316846592
LB_PER_US_SHORT_TON = 2000
LB_PER_METRIC_TON = 2204.62262185
FEET_PER_UNIT = {'ft': 1, 'in': 1 / 12, 'yd': 3, 'm': 1 / 0.3048}
DATA_PATH = Path(__file__).resolve().parent.parent / 'data' / 'material_densities.json'


def _number(value, name, positive=False):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f'{name} must be a finite number')
    if value <= 0 if positive else value < 0:
        raise ValueError(f'{name} must be {"positive" if positive else "nonnegative"}')
    return value


def _feet(value, unit, name):
    _number(value, name)
    if unit not in FEET_PER_UNIT:
        raise ValueError(f'{name}_unit must be one of ft, in, yd, m')
    return value * FEET_PER_UNIT[unit]


def _ceil_count(quantity):
    # Ignore only floating-point noise at exact whole-package boundaries.
    return math.ceil(quantity - 8 * 2.220446049250313e-16 * max(1, quantity))


def calc_volume(length, width, depth, length_unit='ft', width_unit='ft', depth_unit='in'):
    """Return unrounded net rectangular volume in cubic feet, yards and meters."""
    cubic_feet = (_feet(length, length_unit, 'length') *
                  _feet(width, width_unit, 'width') *
                  _feet(depth, depth_unit, 'depth'))
    return {'cubic_feet': cubic_feet, 'cubic_yards': cubic_feet / FT3_PER_YD3,
            'cubic_meters': cubic_feet * M3_PER_FT3}


def calc_material_order(length, width, depth, *, material='cubic-yard', variant=None,
                        length_unit='ft', width_unit='ft', depth_unit='in',
                        waste_pct=None, compaction_pct=None, density_lb_ft3=None,
                        price_per_unit=None, price_basis='cubic_yard', bag_label=None):
    """Order allowance is additive: net volume × (1 + (waste + compaction)/100).

    An explicit 0 disables the corresponding default. Counts are rounded up;
    volumes, weights and costs retain full floating-point precision.
    """
    with DATA_PATH.open(encoding='utf-8') as file:
        data = json.load(file)
    matches = [row for row in data['materials'] if row['material'] == material]
    if not matches:
        raise ValueError(f'unknown material: {material}')
    if variant is not None:
        matches = [row for row in matches if row['variant'] == variant]
        if not matches:
            raise ValueError(f'unknown variant for {material}: {variant}')
    selected = matches[0]
    density = selected['density_lb_ft3'] if density_lb_ft3 is None else density_lb_ft3
    _number(density, 'density_lb_ft3', positive=True)
    default = selected['default_allowance_pct']
    waste = (0 if material == 'fill-dirt' else default) if waste_pct is None else waste_pct
    compaction = (default if material == 'fill-dirt' else 0) if compaction_pct is None else compaction_pct
    _number(waste, 'waste_pct')
    _number(compaction, 'compaction_pct')
    net = calc_volume(length, width, depth, length_unit, width_unit, depth_unit)
    cubic_feet = net['cubic_feet'] * (1 + (waste + compaction) / 100)
    cubic_yards = cubic_feet / FT3_PER_YD3
    pounds = cubic_feet * density
    us_short_tons = pounds / LB_PER_US_SHORT_TON
    metric_tons = pounds / LB_PER_METRIC_TON
    bags = {bag['label']: _ceil_count((cubic_feet if bag['basis'] == 'volume_ft3' else pounds) / bag['size'])
            for bag in selected['bags']}
    truckloads = {name: _ceil_count(cubic_yards / capacity)
                  for name, capacity in data['truck_capacities_yd3'].items()}
    if price_per_unit is not None:
        _number(price_per_unit, 'price_per_unit')
    prices = {'cubic_yard': cubic_yards, 'us_short_ton': us_short_tons,
              'metric_ton': metric_tons}
    if price_basis == 'bag':
        if bag_label not in bags:
            raise ValueError('bag_label must match an available bag for bag pricing')
        quantity = bags[bag_label]
    elif price_basis in prices:
        quantity = prices[price_basis]
    else:
        raise ValueError('price_basis must be cubic_yard, us_short_ton, metric_ton or bag')
    return {'material': material, 'variant': selected['variant'], 'density_lb_ft3': density,
            'waste_pct': waste, 'compaction_pct': compaction, 'net': net,
            'order': {'cubic_feet': cubic_feet, 'cubic_yards': cubic_yards,
                      'cubic_meters': cubic_feet * M3_PER_FT3},
            'pounds': pounds, 'us_short_tons': us_short_tons, 'metric_tons': metric_tons,
            'bags': bags, 'truckloads': truckloads,
            'cost_estimate': None if price_per_unit is None else quantity * price_per_unit,
            'price_basis': price_basis}


def main():
    parser = argparse.ArgumentParser(description='Estimate bulk material order quantities (unrounded JSON).')
    for dimension in ('length', 'width', 'depth'):
        parser.add_argument(dimension, type=float)
        parser.add_argument('--' + dimension + '-unit', choices=FEET_PER_UNIT, default='in' if dimension == 'depth' else 'ft')
    parser.add_argument('--material', default='cubic-yard')
    parser.add_argument('--variant')
    parser.add_argument('--waste-pct', type=float)
    parser.add_argument('--compaction-pct', type=float)
    parser.add_argument('--density-lb-ft3', type=float)
    parser.add_argument('--price-per-unit', type=float)
    parser.add_argument('--price-basis', choices=('cubic_yard', 'us_short_ton', 'metric_ton', 'bag'), default='cubic_yard')
    parser.add_argument('--bag-label')
    args = vars(parser.parse_args())
    length, width, depth = (args.pop(key) for key in ('length', 'width', 'depth'))
    try:
        print(json.dumps(calc_material_order(length, width, depth, **args), indent=2))
    except ValueError as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    main()
