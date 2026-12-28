# Yardage Material Formulas

Dependency-free, auditable construction and landscaping quantity estimates in Python and Node.js. The libraries return **unrounded intermediate results**; round only for display, or up for full bags and truckloads. Values are planning estimates, not a structural design, supplier quotation, or legal truck payload rating.

**Use the live interactive calculators:** [YardageCalcs home](https://yardagecalcs.com/) · [Fill dirt calculator](https://yardagecalcs.com/fill-dirt-calculator)

| Material calculator | Key preset |
| --- | --- |
| [Cubic yard](https://yardagecalcs.com/cubic-yard-calculator) | Generic 100 lb/ft³ reference |
| [Gravel](https://yardagecalcs.com/gravel-calculator) | #57 stone, pea gravel, road base |
| [Asphalt](https://yardagecalcs.com/asphalt-calculator) | Compacted HMA 145 lb/ft³ |
| [Concrete](https://yardagecalcs.com/concrete-calculator) | 150 lb/ft³; 40/60/80 lb bags |
| [Mulch](https://yardagecalcs.com/mulch-calculator) | Hardwood/bark, 2/3 ft³ bags |
| [Topsoil](https://yardagecalcs.com/topsoil-calculator) | Screened loam 80 lb/ft³ |
| [Sand](https://yardagecalcs.com/sand-calculator) | Paver/play sand 100 lb/ft³ |

## Formula reference

| Output | Exact formula / convention |
| --- | --- |
| Convert dimension to ft | ft → × 1; in → ÷ 12; yd → × 3; m → ÷ 0.3048 (international foot) |
| Net ft³ | length_ft × width_ft × depth_ft |
| Net yd³ | net ft³ ÷ 27 |
| Net m³ | net ft³ × 0.028316846592 |
| Order ft³ | net ft³ × (1 + (waste % + compaction %) ÷ 100) |
| Order yd³ / m³ | order ft³ ÷ 27 / order ft³ × 0.028316846592 |
| Pounds | order ft³ × density lb/ft³ |
| US short tons | pounds ÷ 2,000 |
| Metric tons | pounds ÷ 2,204.62262185 |
| Bags | ceil(order ft³ ÷ advertised bag yield ft³), or ceil(pounds ÷ bag weight lb) |
| 10 / 14 yd³ loads | ceil(order yd³ ÷ 10) / ceil(order yd³ ÷ 14) |
| Estimated cost | selected **unrounded** yards or tons × unit price; bag pricing uses **whole bags** × bag price |

Constants follow the [NIST unit conversion tables](https://www.nist.gov/pml/owm/metric-si/unit-conversion) and the [live calculators](https://yardagecalcs.com/). The supplied decimal for pounds per metric ton is deliberately used as specified, rather than silently replacing it with a different precision. Volume and weight are independent: changing moisture or material density changes weight, not cubic yards. The default allowance is 10% for most materials, 15% compaction for loose fill; explicit zero overrides a default. Waste and compaction are **added** as percentages of net volume, not compounded. Confirm delivered densities, finished thickness, compaction and local truck legal payload with your supplier/engineer.

| Preset | Density (lb/ft³) | US short tons/yd³ | Bags / notes |
| --- | ---: | ---: | --- |
| Generic cubic yard | 100 | 1.3500 | 0.5 / 0.75 / 1 / 2 / 3 ft³ reference bags |
| Crushed stone #57 | 105 | 1.4175 | 50 lb bags |
| Pea gravel | 100 | 1.3500 | 50 lb bags |
| Road base / crusher run | 111 | 1.4985 | 50 lb bags |
| Compacted HMA | 145 | 1.9575 | Bulk |
| Normal-weight concrete | 150 | 2.0250 | 40 / 60 / 80 lb bags yield 0.30 / 0.45 / 0.60 ft³ |
| Dry hardwood mulch | 35 | 0.4725 | 2 / 3 ft³ bags |
| Bark mulch | 30 | 0.4050 | 2 / 3 ft³ bags |
| Screened loam topsoil | 80 | 1.0800 | 40 lb retail bag nominal yield 0.75 ft³ |
| Dry paver/play sand | 100 | 1.3500 | 50 lb bags |
| Loose screened fill dirt | 75 | 1.0125 | +15% order allowance; field shrinkage often 15–25% |
| Compacted structural fill | 95 | 1.2825 | Weight at compacted density, not necessarily delivered bulk density |

Full variant data and sources: [`data/material_densities.json`](data/material_densities.json) and its flattened [`data/material_densities.csv`](data/material_densities.csv). Per-project **recommended depths, allowances and truck volumes**: [`data/depth_guides.json`](data/depth_guides.json). These guides are indicative; engineering drawings and supplier tickets take precedence. Truck load counts are **volume-only** and can exceed axle/payload restrictions, especially for wet or dense material.

## Python (3.10+)

```python
from python.yardage import calc_volume, calc_material_order

print(calc_volume(20, 15, 6))  # depth defaults to inches; 150 ft³
order = calc_material_order(20, 15, 6, material='fill-dirt',
                            price_per_unit=45, price_basis='cubic_yard')
print(order['order']['cubic_yards'])       # 6.388888888888889
print(order['truckloads']['single_axle']) # 1
print(order['cost_estimate'])              # 287.5
```

```sh
python -m python.yardage 20 15 6 --material fill-dirt --price-per-unit 45
```

## JavaScript (Node.js 20+ ESM)

```js
import { calc_volume, calc_material_order } from './js/yardage.mjs';

console.log(calc_volume(20, 15, 6));
const order = calc_material_order(20, 15, 6, {
  material: 'fill-dirt', price_per_unit: 45, price_basis: 'cubic_yard',
});
console.log(order.order.cubic_yards, order.truckloads.single_axle, order.cost_estimate);
```

```sh
node js/yardage.mjs 20 15 6 --material fill-dirt --price-per-unit 45
```

Both functions accept `length`, `width`, and `depth` in that order. Each dimension has its own `length_unit`, `width_unit`, or `depth_unit` (`ft`, `in`, `yd`, `m`; defaults `ft`, `ft`, `in`). Python accepts keyword arguments; JS accepts a fourth options object with the same option names. `calc_material_order` adds `material`, `variant`, `waste_pct`, `compaction_pct`, `density_lb_ft3`, `price_per_unit`, `price_basis` (`cubic_yard`, `us_short_ton`, `metric_ton`, `bag`), and `bag_label` for bag pricing. All monetary inputs must use the same currency; no currency conversion is performed. Missing prices yield `null`/`None`. Invalid dimensions, prices, densities, units and presets raise errors. Rectangular-prism geometry only: irregular areas should be subdivided and summed.

## Test without installing packages

```sh
python -m unittest discover -s tests -p 'test_yardage.py' -v
node --test tests/test_yardage.mjs
```

The Python suite also launches the JS CLI for **exact full-object equality** across every shared case in [`tests/cases.json`](tests/cases.json), including mixed units, all material families, alternate grades, zero allowances and pricing. Node must be on `PATH` for the parity test; no package manager or third-party libraries are required.

MIT licensed; see [LICENSE](LICENSE).
