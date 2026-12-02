#!/usr/bin/env python3
"""Build the shop metafield custom.lab_results: the published lab results page's data, one row per
tested product we sell, from the context repo (data/nutrition). Run after `git -C ~/dev/seatopia-context pull`.

Sources
  summary/product_nutrition_summary.csv   per-serving means + per-100 g values, sample counts, labs
  lab/resolved/seatopianutritionresolved.csv   ALA per 100 g (resolved rows)
  coas/coa_index.csv + microplastics/microplastics_coa_mapping.csv   microplastics certificates (public URLs)
  PRODUCTS (below)   catalogue name, farm, pages, product handle, image, Edacious embed config, which SKU's serving

Writes scripts/nutrition/lab_results.json (the metafield value, pretty) and prints the slim size.
"""
import csv, json, subprocess, datetime
from pathlib import Path

CTX = Path.home() / 'dev/seatopia-context'
NUT = CTX / 'data/nutrition'
OUT = Path(__file__).with_name('lab_results.json')

# slug -> catalogue facts (hand-kept; the numbers are never typed here)
PRODUCTS = [
  dict(slug='ora-king-salmon', sku='SF-OKS-KGS-SHP-001', name='King Salmon', species='King salmon', farm='Ora King', farm_page='ora-king-salmon-new-zealand', product='king-salmon', image='https://cdn.shopify.com/s/files/1/0222/9882/0682/files/king-salmon-skin-on-sushi-grade-85oz-portions-9943955.jpg?v=1761679982', edacious=''),
  dict(slug='mt-cook-king-salmon', sku='SF-MCA-KGS-SHP-001', name='Alpine King Salmon', species='King salmon', farm='Mt. Cook Alpine Salmon', farm_page='mt-cook-alpine-salmon', product='mt-cook-alpine-salmon-7oz-filet', image='https://cdn.shopify.com/s/files/1/0222/9882/0682/files/new-zealand-king-salmon-portion-1.png?v=1762448269', edacious='5wfy5l'),
  dict(slug='bakkafrost-atlantic-salmon-fillet', sku='SF-BAK-ATS-SHP-002', name='Atlantic Salmon', species='Atlantic salmon', farm='Bakkafrost', farm_page='bakkafrost-atlantic-salmon', product='atlantic-salmon-2x-6oz-portions', image='https://cdn.shopify.com/s/files/1/0222/9882/0682/files/atlantic-salmon-764055.jpg?v=1762447926', edacious='huzutw'),
  dict(slug='caleta-bay-steelhead-trout-loin', sku='SF-CLB-STT-SHP-002', name='Steelhead, Sashimi Loin', species='Steelhead', farm='Caleta Bay', farm_page='caleta-bay-steelhead-trout', product='steelhead-sashimi-loin-12oz', image='https://cdn.shopify.com/s/files/1/0222/9882/0682/files/steelhead-sashimi-loin-3702044.png?v=1778685981', edacious='8uxc5v'),
  dict(slug='smoked-steelhead-trout-lox', sku='SF-CLB-STT-SHP-001', name='Steelhead, Cold-Smoked Lox', species='Steelhead', farm='Caleta Bay', farm_page='caleta-bay-steelhead-trout', product='seatopia-steelhead-4oz-smoked', image='https://cdn.shopify.com/s/files/1/0222/9882/0682/files/smoked.jpg?v=1762449749', edacious=''),
  dict(slug='mcfarland-springs-rainbow-trout', sku='SF-MCF-RBT-SHP-001', name='Rainbow Trout Fillets', species='Rainbow trout', farm='McFarland Springs', farm_page='mcfarland-springs', product='mcfarland-springs-rainbow-trout', image='https://cdn.shopify.com/s/files/1/0222/9882/0682/files/rainbow-trout-fillets-6879238.png?v=1796207713', edacious=''),
  dict(slug='mcfarland-springs-trout-dogs', sku='SF-MCF-RBT-BLK-001', name='Rainbow Trout Hot Dogs', species='Rainbow trout', farm='McFarland Springs', farm_page='mcfarland-springs', product='mcfarland-springs-trout-hot-dogs', image='https://cdn.shopify.com/s/files/1/0222/9882/0682/files/mcfarland-springs-trout-dogs-4577940.jpg?v=1757951321', edacious=''),
  dict(slug='smoke-in-chimneys-rainbow-trout', sku='SF-SIC-RBT-BLK-001', name='Whole Trout', species='Rainbow trout', farm='Smoke in Chimneys', farm_page='smoke-in-chimneys', product='whole-trout-12oz', image='https://cdn.shopify.com/s/files/1/0222/9882/0682/files/whole-trout-3308545.png?v=1778685983', edacious=''),
  dict(slug='esteros-lubimar-branzino-fillet', sku='SF-EST-BRZ-SHP-001', name='Branzino', species='Branzino', farm='Esteros Lubimar', farm_page='esteros-lubimar', product='branzino-bundle-2x-6oz-portions', image='https://cdn.shopify.com/s/files/1/0222/9882/0682/files/fish-shell-variety-box-482096.jpg?v=1772138103', edacious='1cbnnf'),
  dict(slug='esteros-lubimar-sea-bream-fillet', sku='SF-EST-BRE-SHP-001', name='Bream', species='Sea bream', farm='Esteros Lubimar', farm_page='esteros-lubimar', product='bream-6oz-filets', image='https://cdn.shopify.com/s/files/1/0222/9882/0682/files/bream-8830971.png?v=1778685982', edacious=''),
  dict(slug='barramundi', sku='SF-AUS-BRM-SHP-001', name='Barramundi', species='Barramundi', farm='Australis', farm_page='australis-barramundi', product='barramundi-2-pack', image='https://cdn.shopify.com/s/files/1/0222/9882/0682/files/fish-shell-variety-box-752110.jpg?v=1772138103', edacious=''),
  dict(slug='yellowtail-sashimi-loin', sku='SF-KFC-YLT-SHP-001', name='Yellowtail, Sashimi Loin', species='Yellowtail', farm='The Kingfish Company', farm_page='the-kingfish-company', product='', image='https://cdn.shopify.com/s/files/1/0222/9882/0682/files/sushi-grade-kingfish-hiramasa.jpg', edacious=''),
  dict(slug='half-shell-scallops', sku='SF-SEC-SCL-SHP-001', name='Half-Shell Scallops', species='Scallops', farm='Seacorp', farm_page='peruvian-scallops-seacorp', product='half-shell-scallops-2x-12oz-bag', image='https://cdn.shopify.com/s/files/1/0222/9882/0682/files/fish-shell-variety-box-336538.jpg?v=1775063440', edacious=''),
  dict(slug='mangrove-black-tiger-shrimp', sku='SF-TAR-BTS-SHP-001', name='Mangrove Black Tiger Shrimp', species='Black tiger shrimp', farm='Tarakan', farm_page='mangrove-shrimp', product='black-tiger-shrimp-mangrove-regeneration', image='https://cdn.shopify.com/s/files/1/0222/9882/0682/files/mangrove-black-tiger-shrimp-3999269.jpg?v=1778603050', edacious='8ufvay'),
  dict(slug='marshallberg-classic-osetra-caviar', sku='SF-MAR-OST-BLK-001', name='Osetra Caviar', species='Sturgeon caviar', farm='Marshallberg Farm', farm_page='marshallberg-oserta-caviar', product='marshallberg-classic-osetra-caviar', image='https://cdn.shopify.com/s/files/1/0222/9882/0682/files/marshallberg-classic-osetra-caviar-7229765.png?v=1778685981', edacious=''),
  dict(slug='salmon-roe-caviar', sku='SF-YRV-SLC-BLK-001', name='Salmon Roe Caviar', species='Salmon roe', farm='Yarra Valley', farm_page='yarra-valley-caviar', product='lab-tested-salmon-roe-caviar', image='https://cdn.shopify.com/s/files/1/0222/9882/0682/files/yarra-valley-first-harvest-salmon-caviar-30g-330834.png?v=1762445405', edacious=''),
]

def num(v):
    try: return float(str(v).replace(',', ''))
    except Exception: return None

summary = {}
with open(NUT / 'summary/product_nutrition_summary.csv', newline='', encoding='utf-8') as f:
    for r in csv.DictReader(f):
        if r['sku']: summary[r['sku']] = r

ala = {}
with open(NUT / 'lab/resolved/seatopianutritionresolved.csv', newline='', encoding='utf-8') as f:
    for r in csv.DictReader(f):
        if 'ALA' in r['analyte'] and r['unit'] == 'g/100g' and num(r['value']) is not None:
            ala.setdefault(r['product_slug'], num(r['value']))

mp_index = {}; mp_by_farm = {}
with open(NUT / 'coas/coa_index.csv', newline='', encoding='utf-8') as f:
    for r in csv.DictReader(f):
        if r['edacious_slug']: mp_index[r['edacious_slug']] = r
        if r['farm']: mp_by_farm.setdefault(r['farm'].strip().lower(), r)
# products that share a farm's certificate (one sample set covers the farm's steelhead products)
MP_ALIAS = {'smoked-steelhead-trout-lox': 'caleta-bay-steelhead-trout-loin'}
mp_url = {}
with open(NUT / 'microplastics/microplastics_coa_mapping.csv', newline='', encoding='utf-8') as f:
    for r in csv.DictReader(f):
        mp_url[r['SKU']] = r['Source URL']

def mercury(r):
    v = r.get('mercury_ppm', '')
    n = num(v)
    return {'ppm': n, 'belowLoq': n is None and 'LOQ' in v, 'source': r.get('mercury_source', ''), 'n': int(num(r.get('mercury_n')) or 0)}

rows = []
for p in PRODUCTS:
    s = summary.get(p['sku'])
    if not s:
        print('no summary row for', p['sku']); continue
    oz = num(s['serving_oz']); g = num(s['serving_g'])
    per100 = {
        'epaMg': round((num(s['epa_per100g']) or 0) * 1000), 'dhaMg': round((num(s['dha_per100g']) or 0) * 1000),
        'alaMg': round((ala.get(p['slug']) or 0) * 1000), 'omega3Mg': round((num(s['omega3_total_per100g']) or 0) * 1000),
        'proteinG': num(s['protein_per100g']), 'vitaminDMcg': num(s['vitamin_d_per100g']), 'seleniumMcg': num(s['selenium_per100g']),
    }
    factor = (g or 0) / 100.0
    per_serving = {
        'epaMg': num(s['epa_mg_per_serving']), 'dhaMg': num(s['dha_mg_per_serving']), 'epaDhaMg': num(s['epa_dha_mg_per_serving']),
        'alaMg': round(per100['alaMg'] * factor), 'omega3Mg': round(per100['omega3Mg'] * factor),
        'proteinG': num(s['protein_g_per_serving']), 'vitaminDMcg': num(s['vitamin_d_mcg_per_serving']), 'seleniumMcg': num(s['selenium_mcg_per_serving']),
    }
    vd_note = s['vitamin_d_mcg_per_serving'] if num(s['vitamin_d_mcg_per_serving']) is None else ''
    url = mp_url.get(p['sku'], '')
    mp = mp_index.get(p['slug']) or mp_index.get(MP_ALIAS.get(p['slug'], '')) or {}
    # a farm-level certificate only counts for a product the mapping actually points at (never the
    # Trout Dogs certificate for the trout fillet: different product)
    if not mp and url:
        mp = mp_by_farm.get(p['farm'].split(' Alpine')[0].split(' Farm')[0].strip().lower(), {})
    if not url:
        mp = {}
    mp_result = (mp.get('result') or '').strip()
    if mp_result.startswith('ND') or mp_result.startswith('No microplastics detected'):
        mp_status = 'nd'
    elif mp_result:
        mp_status = 'tested'
    else:
        mp_status = 'none'
    rows.append({
        'slug': p['slug'], 'sku': p['sku'], 'name': p['name'], 'species': p['species'], 'farm': p['farm'],
        'farmPage': p['farm_page'], 'product': p['product'], 'image': p['image'], 'edacious': p['edacious'],
        'servingOz': oz, 'servingG': g, 'n': int(num(s['epa_n']) or 0), 'lab': s['epa_source'] or 'Edacious',
        'perServing': per_serving, 'per100g': per100, 'vitaminDNote': vd_note,
        'mercury': mercury(s),
        'microplastics': {'status': mp_status, 'result': mp_result, 'lab': mp.get('lab', ''), 'lot': (mp.get('coa_file') or '').split('Lot_')[-1].replace('.pdf', '').replace('COA', '').strip('_') if 'Lot_' in (mp.get('coa_file') or '') else '', 'url': url},
    })

ctx_commit = subprocess.run(['git', '-C', str(CTX), 'rev-parse', '--short', 'HEAD'], capture_output=True, text=True).stdout.strip()
out = {
    '_generated': datetime.date.today().isoformat(), '_contextCommit': ctx_commit,
    '_basis': 'Per-serving means across samples tested by Edacious (product_nutrition_summary.csv); mercury from Light Labs where Edacious read below LOQ; microplastics certificates from coa_index.csv. Values vary by sample and season.',
    'products': rows,
}
OUT.write_text(json.dumps(out, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')
slim = json.dumps(out, separators=(',', ':'), ensure_ascii=False)
Path(__file__).with_name('lab_results.min.json').write_text(slim, encoding='utf-8')
print(f'{len(rows)} products, context {ctx_commit}, {len(slim)} bytes -> {OUT}')
for r in rows:
    print(f"  {r['name']:28s} {r['servingOz']} oz  EPA+DHA {r['perServing']['epaDhaMg']}  ALA {r['perServing']['alaMg']}  n={r['n']}  Hg {r['mercury']}  MP {r['microplastics']['status']} {r['microplastics']['lot']} {'url' if r['microplastics']['url'] else 'NO URL'}")
