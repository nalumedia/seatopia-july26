#!/usr/bin/env python3
"""Build the custom.box_components variant metafields for single-species products from ColdTrack kits.

Inputs (this folder):
  kits_from_coldtrack.json   current kit definitions per sellable variant SKU, pulled from ColdTrack through
                             the DeepBlue connector (lookup_kit by product id); re-pull when a farm or pack changes
  ../nutrition/shop_metafields.json  omega_by_sku, for the component display names "<Farm>, <Species> (<size>oz)";
                             component_names.json (optional) overrides / fills names that file lacks

Output:
  box_components_metafields.json  the exact `metafields` array for one or more metafieldsSet calls (25 per call):
                             [{ownerId, namespace: custom, key: box_components, type: json, value}], value being
                             [{sku, name, quantity}] in the same shape the Curated Boxes variants carry.

The theme (sections/uikit-box-contents.liquid) reads a product's own variant metafield first and the Curated
Boxes product second, so after metafieldsSet nothing in the theme needs to change when a farm changes.
"""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
kits = json.loads((HERE / 'kits_from_coldtrack.json').read_text())
omega = json.loads((HERE.parent / 'nutrition' / 'shop_metafields.json').read_text())['omega_by_sku']
names_path = HERE / 'component_names.json'
overrides = json.loads(names_path.read_text()) if names_path.exists() else {}

def display_name(sku, fallback):
    if sku in overrides:
        return overrides[sku]
    if sku in omega and omega[sku].get('name'):
        return omega[sku]['name']
    return (fallback or sku).strip()

out, missing = [], []
for sku, kit in sorted(kits['kits'].items()):
    comps = []
    for c in kit['components']:
        name = display_name(c['sku'], c.get('name'))
        if c['sku'] not in omega and c['sku'] not in overrides:
            missing.append((sku, c['sku']))
        comps.append({'sku': c['sku'], 'name': name, 'quantity': c['quantity']})
    out.append({'ownerId': kit['variantId'], 'namespace': 'custom', 'key': 'box_components', 'type': 'json',
                'value': json.dumps(comps, separators=(',', ':'))})

(HERE / 'box_components_metafields.json').write_text(json.dumps(out, indent=1) + '\n')
print(f'{len(out)} variant metafields -> box_components_metafields.json')
for sku, comp in missing:
    print(f'  no omega/name row for component {comp} (kit {sku}); name taken from ColdTrack')
