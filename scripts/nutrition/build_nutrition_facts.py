#!/usr/bin/env python3
"""
Build snippets/nutrition-facts-data.liquid: the FDA-rounded values behind the Nutrition Facts panel
(snippets/nutrition-facts.liquid), one row per component SKU, from the Seatopia context repo.

Source: data/nutrition/lab/resolved/seatopianutritionresolved.csv (Edacious means per 100 g, raw, as packaged).
Serving size: the same serving the site already quotes for that SKU (product_nutrition_summary.csv, or
pending_components.json), so the panel and the omega-3 figure on the page share one basis.

Rounding: 21 CFR 101.9(c). %DV from the unrounded amount, adult DVs. Poly/monounsaturated fat and selenium are
listed because we make omega-3 and selenium statements (101.9(c)(2)(iii)-(iv), (c)(8)(ii)).
Basis: as packaged (raw), per 101.9(j)(11)(i): our published claims are as-packaged values.

Not measured by the lab, so derived or assumed here:
  calories       4/4/9 general factors, 101.9(c)(1)(i)(B)
  carbohydrate   0 g for plain raw finfish only. MAX_REMAINDER guards it: water + protein + fat must leave no more
                 than normal fish ash. Shellfish (glycogen) and anything cured or seasoned is never assumed.
  fiber, sugars  0 g on the same grounds.

Usage: python3 scripts/nutrition/build_nutrition_facts.py   (re-run after each lab refresh, commit the snippet)
"""
import csv, json, math, os, sys
from pathlib import Path

HERE = Path(__file__).parent
NUT = Path(os.path.expanduser(os.environ.get('SEATOPIA_CONTEXT', '~/dev/seatopia-context'))) / 'data/nutrition'
OUT = HERE.parent.parent / 'snippets/nutrition-facts-data.liquid'

# Plain raw finfish cleared for a panel.
FINFISH = ['SF-BAK-ATS-SHP-002', 'SF-CSO-KGS-SHP-001', 'SF-OKS-KGS-SHP-001', 'SF-MCA-KGS-SHP-001',
           'SF-CLB-STT-SHP-009', 'SF-CLB-STT-SHP-002', 'SF-MCF-RBT-SHP-001']
# Held, and what each needs before it can be listed:
#   SF-SEC-SCL-SHP-001/-009  scallops: total carbohydrate or ash from Edacious (they carry real carbohydrate)
#   SF-SIC-RBT-BLK-001       whole trout: calcium 259 mg/100 g suggests bone in the sample; 6 oz serving counts head and bone
#   SF-SIC-RBT-BLK-005       smoked trout: no panel of its own (raw trout data must not stand in for a smoked product)
#   SF-MCF-RBT-BLK-001       trout dogs: carbohydrate on 1 of 4 samples, no total or added sugars
#   SF-TAR-BTS-SHP-001       shrimp: newest Edacious results
MAX_REMAINDER = 2.0  # g per 100 g
OZ_G = 28.3495
NAMES = {'fat': 'Total Fats', 'sat': 'Saturated Fat (SFA)', 'trans': 'Trans Fatty Acids (TFA)',
         'poly': 'Polyunsaturated Fat (PUFA)', 'mono': 'Monounsaturated Fat (MUFA)', 'chol': 'Cholesterol',
         'sodium': 'Sodium', 'protein': 'Protein', 'vitd': 'Vitamin D', 'calcium': 'Calcium', 'iron': 'Iron',
         'potassium': 'Potassium', 'selenium': 'Selenium', 'moisture': 'Moisture'}
UNITS = {k: 'g/100g' for k in ('fat', 'sat', 'trans', 'poly', 'mono', 'protein', 'moisture')}
UNITS.update({k: 'mg/100g' for k in ('chol', 'sodium', 'calcium', 'iron', 'potassium')})
UNITS.update({'vitd': 'mcg/100g', 'selenium': 'mcg/100g'})
DV = {'fat': 78, 'sat': 20, 'chol': 300, 'sodium': 2300, 'vitd': 20, 'calcium': 1300, 'iron': 18, 'potassium': 4700, 'selenium': 55}

def near(x, step):
    return math.floor(x / step + 0.5 + 1e-9) * step
def fmt(x):
    return f'{x:.1f}'.rstrip('0').rstrip('.')
def r_cal(x): return 0 if x < 5 else near(x, 5) if x <= 50 else near(x, 10)
def r_fat(x): return 0 if x < .5 else near(x, .5) if x < 5 else near(x, 1)
def r_chol(x): return '0' if x < 2 else 'less than 5' if x < 5 else fmt(near(x, 5))
def r_sod(x): return 0 if x < 5 else near(x, 5) if x <= 140 else near(x, 10)
def dv_macro(k, x): return int(near(100 * x / DV[k], 1))
def dv_micro(k, x):
    p = 100 * x / DV[k]
    return int(0 if p < 2 else near(p, 2) if p <= 10 else near(p, 5) if p <= 50 else near(p, 10))

FIELDS = ['oz', 'g', 'cal', 'fat', 'fat_dv', 'sat', 'sat_dv', 'trans', 'poly', 'mono', 'chol', 'chol_dv', 'sodium', 'sodium_dv',
          'protein', 'vitd', 'vitd_dv', 'calcium', 'calcium_dv', 'iron', 'iron_dv', 'potassium', 'potassium_dv', 'selenium', 'selenium_dv']

def panel(per100, oz):
    g = oz * OZ_G
    v = {k: x * g / 100 for k, x in per100.items()}
    return {'oz': fmt(oz), 'g': int(near(g, 1)), 'cal': int(r_cal(4 * v['protein'] + 9 * v['fat'])),
            'fat': fmt(r_fat(v['fat'])), 'fat_dv': dv_macro('fat', v['fat']), 'sat': fmt(r_fat(v['sat'])), 'sat_dv': dv_macro('sat', v['sat']),
            'trans': fmt(r_fat(v['trans'])), 'poly': fmt(r_fat(v['poly'])), 'mono': fmt(r_fat(v['mono'])),
            'chol': r_chol(v['chol']), 'chol_dv': dv_macro('chol', v['chol']), 'sodium': int(r_sod(v['sodium'])), 'sodium_dv': dv_macro('sodium', v['sodium']),
            'protein': int(near(v['protein'], 1)), 'vitd': fmt(near(v['vitd'], .1)), 'vitd_dv': dv_micro('vitd', v['vitd']),
            'calcium': int(near(v['calcium'], 10)), 'calcium_dv': dv_micro('calcium', v['calcium']), 'iron': fmt(near(v['iron'], .1)), 'iron_dv': dv_micro('iron', v['iron']),
            'potassium': int(near(v['potassium'], 10)), 'potassium_dv': dv_micro('potassium', v['potassium']),
            'selenium': int(near(v['selenium'], 1)), 'selenium_dv': dv_micro('selenium', v['selenium'])}

def main():
    lab = {}
    for r in csv.DictReader(open(NUT / 'lab/resolved/seatopianutritionresolved.csv', newline='', encoding='utf-8')):
        lab.setdefault(r['product_slug'], {})[r['analyte']] = r
    where = {r['sku']: (r['product_slug'], float(r['serving_oz'])) for r in
             csv.DictReader(open(NUT / 'summary/product_nutrition_summary.csv', newline='', encoding='utf-8')) if r['sku'] and r['serving_oz']}
    for sku, p in json.loads((HERE / 'pending_components.json').read_text()).items():
        if isinstance(p, dict) and 'slug' in p:
            where[sku] = (p['slug'], p['serving_oz'])
    rows = []
    for sku in FINFISH:
        slug, oz = where[sku]
        per100 = {}
        for k, a in NAMES.items():
            r = lab[slug].get(a)
            if not r or r['unit'] != UNITS[k]:
                sys.exit(f'{sku}: {a} missing or in an unexpected unit')
            per100[k] = float(r['value'])  # a "<LOQ" here should stop the build, not become a zero
        rest = 100 - per100['moisture'] - per100['protein'] - per100['fat']
        if not -2 <= rest <= MAX_REMAINDER:
            sys.exit(f'{sku}: {rest:.2f} g/100 g unaccounted for; carbohydrate cannot be taken as 0')
        p = panel(per100, oz)
        rows.append((sku, slug, p))
        print(sku, slug, f'remainder {rest:.2f}', p)
    out = ['{%- comment -%}', '  GENERATED by scripts/nutrition/build_nutrition_facts.py. Do not edit by hand.',
           '  ' + '|'.join(FIELDS), '{%- endcomment -%}', '{%- case sku -%}']
    for sku, slug, p in rows:
        out.append(f"  {{%- when '{sku}' -%}}{'|'.join(str(p[f]) for f in FIELDS)}")
    OUT.write_text('\n'.join(out + ['{%- endcase -%}', '']))

if __name__ == '__main__':
    main()
