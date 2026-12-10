#!/usr/bin/env python3
"""Open Food Facts Abfrage (nur Python-Standardbibliothek).

Nutzung:
  python3 off_lookup.py barcode <EAN>
  python3 off_lookup.py suche "<Suchbegriff>" [--limit 5] [--land germany|austria|switzerland|alle]
  python3 off_lookup.py --json ...        # Rohausgabe als JSON statt Text

Gibt Nährwerte pro 100 g (bzw. 100 ml) und, falls vorhanden, pro Portion aus.
"""
import argparse
import json
import sys
import urllib.error
import urllib.parse
import urllib.request

USER_AGENT = "ernaehrung-kalorien-skill/1.0 (Claude skill)"
FIELDS = "code,product_name,product_name_de,generic_name_de,brands,quantity,serving_size,serving_quantity,nutriments,countries_tags,nutriscore_grade"
BASE = "https://world.openfoodfacts.org"

NUTRIENTS = [
    ("kcal", "energy-kcal"),
    ("eiweiss", "proteins"),
    ("fett", "fat"),
    ("ges_fett", "saturated-fat"),
    ("kh", "carbohydrates"),
    ("zucker", "sugars"),
    ("ballaststoffe", "fiber"),
    ("salz", "salt"),
]


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def kcal_from(n, suffix):
    v = n.get("energy-kcal" + suffix)
    if v is None and n.get("energy-kj" + suffix) is not None:
        v = float(n["energy-kj" + suffix]) / 4.184
    if v is None and n.get("energy" + suffix) is not None:  # 'energy' ist in kJ
        v = float(n["energy" + suffix]) / 4.184
    return v


def extract(product):
    n = product.get("nutriments") or {}
    per100, portion = {}, {}
    for key, off in NUTRIENTS:
        if key == "kcal":
            per100[key] = kcal_from(n, "_100g")
            portion[key] = kcal_from(n, "_serving")
        else:
            per100[key] = n.get(off + "_100g")
            portion[key] = n.get(off + "_serving")
    name = product.get("product_name_de") or product.get("product_name") or product.get("generic_name_de") or "?"
    result = {
        "ean": product.get("code"),
        "name": name,
        "marke": product.get("brands"),
        "packung": product.get("quantity"),
        "portion": product.get("serving_size"),
        "pro_100g": per100,
        "pro_portion": portion if any(v is not None for v in portion.values()) else None,
        "nutriscore": (product.get("nutriscore_grade") or "").upper() or None,
    }
    result["warnung"] = plausibility(per100)
    return result


def plausibility(p):
    """Grober Check: Atwater-Faktoren vs. angegebene kcal."""
    try:
        calc = 4 * float(p["eiweiss"]) + 4 * float(p["kh"]) + 9 * float(p["fett"])
        kcal = float(p["kcal"])
    except (TypeError, KeyError, ValueError):
        return "Nährwerte unvollständig"
    if kcal > 30 and abs(calc - kcal) / kcal > 0.25:
        return f"kcal ({kcal:.0f}) passen nicht gut zu den Makros (~{calc:.0f}) – evtl. Alkohol/Zuckeralkohole oder Datenfehler"
    return None


def fmt(v, digits=1):
    if v is None:
        return "–"
    try:
        f = float(v)
    except (TypeError, ValueError):
        return str(v)
    return f"{f:.0f}" if digits == 0 else f"{f:.{digits}f}"


def to_text(r):
    lines = [f"{r['name']} | Marke: {r['marke'] or '–'} | EAN {r['ean']} | Packung: {r['packung'] or '–'}"]
    p = r["pro_100g"]
    lines.append(
        f"  pro 100 g: {fmt(p['kcal'], 0)} kcal | Eiweiß {fmt(p['eiweiss'])} g | Fett {fmt(p['fett'])} g "
        f"(ges. {fmt(p['ges_fett'])}) | KH {fmt(p['kh'])} g (Zucker {fmt(p['zucker'])}) | "
        f"Ballaststoffe {fmt(p['ballaststoffe'])} g | Salz {fmt(p['salz'], 2)} g"
    )
    if r["pro_portion"]:
        q = r["pro_portion"]
        lines.append(
            f"  pro Portion ({r['portion'] or '?'}): {fmt(q['kcal'], 0)} kcal | Eiweiß {fmt(q['eiweiss'])} g | "
            f"Fett {fmt(q['fett'])} g | KH {fmt(q['kh'])} g"
        )
    if r["nutriscore"]:
        lines.append(f"  Nutri-Score: {r['nutriscore']}")
    if r["warnung"]:
        lines.append(f"  ⚠ {r['warnung']}")
    if p["kcal"] is not None:
        short = (r["name"] + (" " + r["marke"].split(",")[0] if r["marke"] else ""))[:40].replace(":", " ")
        vals = "/".join(fmt(p[k]) if p[k] is not None else "0" for k in ("kcal", "eiweiss", "fett", "kh", "ballaststoffe"))
        lines.append(f'  → für naehrwert.py: "{short}:MENGE@{vals}"')
    return "\n".join(lines)


def barcode(code):
    code = "".join(ch for ch in code if ch.isdigit())
    data = fetch(f"{BASE}/api/v2/product/{code}.json?fields={FIELDS}")
    if data.get("status") != 1 or not data.get("product"):
        return []
    return [extract(data["product"])]


def suche(term, limit, land):
    params = {
        "search_terms": term,
        "search_simple": 1,
        "action": "process",
        "json": 1,
        "page_size": limit,
        "fields": FIELDS,
        "lc": "de",
    }
    if land != "alle":
        params.update({"tagtype_0": "countries", "tag_contains_0": "contains", "tag_0": land})
    url = f"{BASE}/cgi/search.pl?" + urllib.parse.urlencode(params)
    data = fetch(url)
    return [extract(p) for p in data.get("products", [])[:limit]]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--json", action="store_true", help="JSON ausgeben")
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("barcode")
    b.add_argument("ean")
    s = sub.add_parser("suche")
    s.add_argument("begriff")
    s.add_argument("--limit", type=int, default=5)
    s.add_argument("--land", default="germany", help="germany | austria | switzerland | alle")
    a = ap.parse_args()

    try:
        results = barcode(a.ean) if a.cmd == "barcode" else suche(a.begriff, a.limit, a.land)
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        print(f"FEHLER: Open Food Facts nicht erreichbar ({e}). "
              "Alternative: Web-Fetch auf https://world.openfoodfacts.org/api/v2/product/<EAN>.json "
              "oder den Kategoriewert mit: python3 scripts/naehrwert.py suche '<Produktart>' (z. B. 'Proteinriegel').", file=sys.stderr)
        sys.exit(2)

    if not results:
        print("Kein Treffer. Tipp: anderen Suchbegriff (Marke + Sorte), --land alle, oder Kategoriewert: naehrwert.py suche '<Produktart>'.")
        sys.exit(1)
    if a.json:
        print(json.dumps(results, ensure_ascii=False, indent=2))
    else:
        print("\n\n".join(to_text(r) for r in results))


if __name__ == "__main__":
    main()
