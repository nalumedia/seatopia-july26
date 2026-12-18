#!/usr/bin/env python3
"""
Build the per-SKU nutrition JSON the theme reads (shop metafields custom.nutrition_by_sku and
custom.omega_by_sku) from the Seatopia context repo's nutrition data, so every surface on the
site quotes the same lab numbers.

Sources (canonical, owner Ryan): ~/dev/seatopia-context/data/nutrition/
  summary/product_nutrition_summary.csv   per-serving EPA, DHA, EPA+DHA, protein, vitamin D,
                                          selenium per tested component SKU (Edacious means)
  products/nutrition_products.csv         package size, servings per package, serving size
  products/catalog_what_we_sell.csv       every front-end SKU -> component SKU and pack name

Output: scripts/nutrition/nutrition_by_sku.json (committed, so the numbers on the site are
traceable to a repo commit) with two maps:
  nutrition_by_sku  keyed by the SKU a cart line carries (pack SKUs AND component SKUs):
                    {name, component, slug, servings (per unit sold), servingOz, perServing{epaMg,
                     dhaMg, epaDhaMg, proteinG, vitaminDMcg, seleniumMcg}, perUnit{epaDhaMg},
                     n, source}
  omega_by_sku      the older shape the curated-boxes funnel reads: {SKU: {name, servingOz,
                    epaDhaMg}} per component SKU, regenerated from the same rows.

Run on demand ("update the nutrition data") after pulling the context repo, then set both shop
metafields from the JSON (metafieldsSet, type json). Rule: figures are used as supplied, never
rounded here; display rounding is the template's job. Claims guide §8.8 governs how they appear.
"""
import csv, json, re, sys, os, subprocess, datetime
from pathlib import Path

CTX = Path(os.path.expanduser(os.environ.get('SEATOPIA_CONTEXT', '~/dev/seatopia-context')))
NUT = CTX / 'data/nutrition'
OUT = Path(__file__).with_name('nutrition_by_sku.json')

def num(s):
    try:
        return float(s)
    except (TypeError, ValueError):
        return None

summary = {}
with open(NUT / 'summary/product_nutrition_summary.csv', newline='', encoding='utf-8') as f:
    for r in csv.DictReader(f):
        summary[r['sku'].strip()] = r

products = {}
with open(NUT / 'products/nutrition_products.csv', newline='', encoding='utf-8') as f:
    for r in csv.DictReader(f):
        products[r['SKU'].strip()] = r

# Component SKUs whose lab-slug link is not yet on the context repo's main branch
# (scripts/nutrition/pending_components.json). Each entry names the Edacious slug, serving size and
# servings per package; the per-serving figures are derived from the slug's per-100 g summary row
# exactly as build_summary.py does. "remap" points front-end SKUs at a different component than the
# catalog CSV says (e.g. the King Salmon packs now ship Creative Salmon). Delete an entry once its
# context PR merges and the catalog carries it.
PENDING = Path(__file__).with_name('pending_components.json')
pending = json.loads(PENDING.read_text()) if PENDING.exists() else {}
remap = pending.pop('remap', {})
OZ_G = 28.3495
for sku, pc in pending.items():
    if sku.startswith('_'):
        continue
    # slug-only rows share an empty SKU, so read the CSV again rather than the SKU-keyed dict
    with open(NUT / 'summary/product_nutrition_summary.csv', newline='', encoding='utf-8') as f:
        row = next((r for r in csv.DictReader(f) if (r.get('product_slug') or '').strip() == pc['slug']), None)
    if not row:
        print(f'  pending {sku}: no summary row for slug {pc["slug"]}', file=sys.stderr); continue
    g = pc['serving_oz'] * OZ_G
    def per(col, scale):  # per-100g -> per serving
        v = num(row.get(col)); return None if v is None else v * g / 100 * scale
    syn = dict(row)
    syn.update({'sku': sku, 'product': pc['name'], 'serving_oz': str(pc['serving_oz']), 'serving_g': f'{g:.1f}',
                'epa_mg_per_serving': f'{round(per("epa_per100g", 1000))}',
                'dha_mg_per_serving': f'{round(per("dha_per100g", 1000))}',
                'epa_dha_mg_per_serving': f'{round(per("epa_dha_per100g_g", 1000))}',
                'protein_g_per_serving': f'{per("protein_per100g", 1):.1f}' if per('protein_per100g', 1) is not None else '',
                'vitamin_d_mcg_per_serving': f'{per("vitamin_d_per100g", 1):.1f}' if per('vitamin_d_per100g', 1) is not None else '',
                'selenium_mcg_per_serving': f'{per("selenium_per100g", 1):.1f}' if per('selenium_per100g', 1) is not None else ''})
    summary[sku] = syn
    products[sku] = {'SKU': sku, 'Servings per package': str(pc.get('servings_per_package', 1))}
    print(f'  pending component {sku} <- {pc["slug"]} ({pc.get("source", "")})')

def component_record(sku):
    s = summary.get(sku)
    if not s or num(s.get('epa_dha_mg_per_serving')) is None:
        return None
    p = products.get(sku, {})
    per_pkg = num(p.get('Servings per package')) or 1.0
    return {
        'name': s['product'],
        'slug': s['product_slug'],
        'servingOz': num(s['serving_oz']),
        'servingsPerPackage': per_pkg,
        'perServing': {
            'epaMg': num(s['epa_mg_per_serving']),
            'dhaMg': num(s['dha_mg_per_serving']),
            'epaDhaMg': num(s['epa_dha_mg_per_serving']),
            'proteinG': num(s['protein_g_per_serving']),
            'vitaminDMcg': num(s['vitamin_d_mcg_per_serving']),
            'seleniumMcg': num(s['selenium_mcg_per_serving']),
            # tested mercury per the summary row: a number in ppm, or "<LOQ" (below the limit of quantitation)
            'mercuryPpm': num(s.get('mercury_ppm')) if num(s.get('mercury_ppm')) is not None else (s.get('mercury_ppm') or None),
        },
        'n': int(num(s.get('epa_n')) or 0),
        'source': s.get('epa_source') or 'Edacious',
    }

by_sku = {}
# component SKUs first (box_components lookups use these)
for sku in summary:
    rec = component_record(sku)
    if rec:
        by_sku[sku] = dict(rec, component=sku, servings=rec['servingsPerPackage'],
                           perUnit={'epaDhaMg': round(rec['perServing']['epaDhaMg'] * rec['servingsPerPackage'], 1)})

# front-end SKUs from the catalog -> component
skipped = []
with open(NUT / 'products/catalog_what_we_sell.csv', newline='', encoding='utf-8') as f:
    for r in csv.DictReader(f):
        sku = r['SKU'].strip(); comp = (r.get('Component SKU') or '').strip(); name = (r.get('Front-end Product Name') or '').strip()
        if not sku or sku in by_sku:
            continue
        if sku in remap:
            comp = remap[sku]
        if ';' in comp or comp in ('', 'N/A'):
            skipped.append((sku, name, 'multi-component or none')); continue
        rec = component_record(comp)
        if not rec:
            skipped.append((sku, name, f'no lab row for {comp}')); continue
        m = re.search(r'(\d+)\s*-\s*Pack', name, re.I)
        packs = int(m.group(1)) if m else 1
        servings = packs * rec['servingsPerPackage']
        by_sku[sku] = dict(rec, component=comp, servings=servings,
                           perUnit={'epaDhaMg': round(rec['perServing']['epaDhaMg'] * servings, 1)},
                           packs=packs, frontName=name)

# curated boxes: every box SKU expands to its components (scripts/nutrition/box_components.json,
# copied from the Curated Boxes product's custom.box_components variant metafields)
boxes_path = Path(__file__).with_name('box_components.json')
if boxes_path.exists():
    for sku, comps in json.loads(boxes_path.read_text()).items():
        if sku.startswith('_'):
            continue
        servings = 0.0; mg = 0.0; parts = []; missing = []
        for c in comps:
            rec = component_record(c['sku'])
            if not rec:
                missing.append(c['sku']); continue
            n = c['quantity'] * rec['servingsPerPackage']
            servings += n; mg += n * rec['perServing']['epaDhaMg']
            parts.append({'sku': c['sku'], 'quantity': c['quantity'], 'servings': n})
        if parts:
            by_sku[sku] = {'name': f'Curated box {sku}', 'component': None, 'slug': None, 'box': True,
                           'components': parts, 'componentsWithoutData': missing,
                           'servings': servings, 'perUnit': {'epaDhaMg': round(mg, 1)},
                           'n': None, 'source': 'Edacious (per component)'}

omega = {sku: {'name': rec['name'], 'servingOz': rec['servingOz'], 'epaDhaMg': rec['perServing']['epaDhaMg']}
         for sku, rec in by_sku.items() if rec['component'] == sku}

ctx_commit = subprocess.run(['git', '-C', str(CTX), 'rev-parse', '--short', 'HEAD'], capture_output=True, text=True).stdout.strip()
out = {
    'generated': datetime.date.today().isoformat(),
    'contextCommit': ctx_commit,
    'basis': 'Per-serving means from Edacious samples (product_nutrition_summary.csv); values vary by sample and season.',
    'nutrition_by_sku': by_sku,
    'omega_by_sku': omega,
}
OUT.write_text(json.dumps(out, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')

# Slim payloads for the two shop metafields (custom.nutrition_by_sku, custom.omega_by_sku), the
# shape every Liquid surface reads: per unit sold EPA+DHA, servings per unit, serving size in oz.
slim = {'_generated': out['generated'], '_contextCommit': ctx_commit, '_basis': out['basis']}
for sku, rec in by_sku.items():
    slim[sku] = {'name': rec['name'], 'servings': rec['servings'], 'servingOz': rec.get('servingOz'),
                 'epaDhaMg': rec['perUnit']['epaDhaMg']}
    # per-serving analytes for surfaces that show the panel in brief (uikit-analytes); boxes have none
    ps = rec.get('perServing')
    if ps and ps.get('epaDhaMg') is not None:
        slim[sku]['perServing'] = {k: ps.get(k) for k in ('epaMg', 'dhaMg', 'epaDhaMg', 'proteinG', 'vitaminDMcg', 'seleniumMcg', 'mercuryPpm')}
        slim[sku]['n'] = rec.get('n')
SLIM = OUT.with_name('shop_metafields.json')
SLIM.write_text(json.dumps({'nutrition_by_sku': slim, 'omega_by_sku': omega}, ensure_ascii=False) + '\n', encoding='utf-8')
print(f'shop metafield payloads -> {SLIM}')
print(f'{len(by_sku)} SKUs ({len(omega)} components), context {ctx_commit} -> {OUT}')
for s in skipped:
    print('  skipped', s)
