import csv
import json
import math
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'python'))
from yardage import (FT3_PER_YD3, M3_PER_FT3, LB_PER_US_SHORT_TON,
                     LB_PER_METRIC_TON, calc_volume, calc_material_order)

CASES = json.loads((ROOT / 'tests' / 'cases.json').read_text())


class YardageTests(unittest.TestCase):
    def test_nist_constants_and_units(self):
        self.assertEqual((FT3_PER_YD3, M3_PER_FT3, LB_PER_US_SHORT_TON, LB_PER_METRIC_TON),
                         (27, 0.028316846592, 2000, 2204.62262185))
        for unit, size in [('ft', 3), ('in', 36), ('yd', 1), ('m', 0.9144)]:
            with self.subTest(unit=unit):
                self.assertAlmostEqual(calc_volume(size, size, size, unit, unit, unit)['cubic_feet'], 27)

    def test_reference_cases(self):
        for case in CASES:
            with self.subTest(case=case):
                result = calc_material_order(*case['dimensions'], **case['options'])
                expected = case.get('expected', {})
                for key, path in [('net_feet', ('net', 'cubic_feet')),
                                  ('order_yards', ('order', 'cubic_yards')),
                                  ('pounds', ('pounds',)), ('us_short_tons', ('us_short_tons',)),
                                  ('single_axle', ('truckloads', 'single_axle'))]:
                    if key in expected:
                        value = result
                        for segment in path:
                            value = value[segment]
                        self.assertAlmostEqual(value, expected[key])
                for label, count in expected.get('bags', {}).items():
                    self.assertEqual(result['bags'][label], count)
                self.assertAlmostEqual(result['metric_tons'], result['pounds'] / LB_PER_METRIC_TON)
                self.assertEqual(result['truckloads']['tandem_axle'], math.ceil(result['order']['cubic_yards'] / 14))

    def test_validation(self):
        for options in [{'material': 'unknown'}, {'material': 'gravel', 'variant': 'unknown'},
                        {'waste_pct': -1}, {'compaction_pct': float('nan')},
                        {'density_lb_ft3': 0}, {'price_per_unit': -1},
                        {'price_basis': 'wrong'}, {'price_basis': 'bag'}]:
            with self.subTest(options=options), self.assertRaises(ValueError):
                calc_material_order(1, 1, 1, **options)
        with self.assertRaises(ValueError):
            calc_volume(-1, 2, 3)
        with self.assertRaises(ValueError):
            calc_volume(1, 2, 3, depth_unit='cm')

    def test_csv_matches_json(self):
        materials = json.loads((ROOT / 'data' / 'material_densities.json').read_text())['materials']
        with (ROOT / 'data' / 'material_densities.csv').open(newline='') as file:
            rows = list(csv.DictReader(file))
        for material in materials:
            matching = [row for row in rows if row['material'] == material['material'] and row['variant'] == material['variant']]
            self.assertEqual(len(matching), max(1, len(material['bags'])))
            for row in matching:
                self.assertEqual(float(row['density_lb_ft3']), material['density_lb_ft3'])

    def test_exact_js_parity(self):
        node = shutil.which('node')
        self.assertIsNotNone(node, 'node must be on PATH to run the exact cross-language parity suite')
        for case in CASES:
            with self.subTest(case=case):
                args = [node, str(ROOT / 'js' / 'yardage.mjs'), *map(str, case['dimensions'])]
                for key, value in case['options'].items():
                    args.extend(['--' + key.replace('_', '-'), str(value)])
                js = json.loads(subprocess.check_output(args, text=True))
                py = calc_material_order(*case['dimensions'], **case['options'])
                self.assertEqual(py, js)


if __name__ == '__main__':
    unittest.main()
