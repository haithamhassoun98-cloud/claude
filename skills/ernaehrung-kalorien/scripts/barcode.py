#!/usr/bin/env python3
"""Barcode (EAN/GTIN) prüfen, aus einem Foto lesen und Produkt nachschlagen.

Nutzung:
  python3 barcode.py 4000417025005            EAN prüfen → eigene Produkte → Open Food Facts
  python3 barcode.py "40004170250?5"          eine unleserliche Ziffer als ? → wird über die Prüfziffer ergänzt
  python3 barcode.py --bild foto.jpg          Barcode aus Foto dekodieren (braucht zxing-cpp oder pyzbar)
  python3 barcode.py 4000417025005 --speichern  Ergebnis in meine_produkte.csv übernehmen
  python3 barcode.py --suche "Skyr Milsani"   Produktsuche per Name (Open Food Facts, Standard: Deutschland)
  --json                                      Rohausgabe als JSON

Ohne Bibliothek liest Claude die Ziffern unter dem Strichcode vom Foto ab; die Prüfziffer
stellt sicher, dass sie richtig gelesen wurden. Nur Python-Standardbibliothek (Bild-Dekodierung optional).
"""
import argparse
import csv
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from etikett import pruefen, speichern  # noqa: E402

USER_AGENT = "ernaehrung-kalorien-skill/3.0 (Claude skill)"
FIELDS = ("code,product_name,product_name_de,generic_name_de,brands,quantity,serving_size,serving_quantity,"
          "nutriments,countries_tags,nutriscore_grade")
BASE = "https://world.openfoodfacts.org"
NUTRIENTS = [("kcal", "energy-kcal"), ("eiweiss", "proteins"), ("fett", "fat"), ("gesfett", "saturated-fat"),
             ("kh", "carbohydrates"), ("zucker", "sugars"), ("ballaststoffe", "fiber"), ("salz", "salt")]


# ----------------------------------------------------------------------------- Prüfziffer

def check_digit(body):
    """GS1-Prüfziffer für die Ziffern ohne Prüfziffer (EAN-8/UPC-A/EAN-13/GTIN-14)."""
    s = sum(int(d) * (3 if i % 2 == 0 else 1) for i, d in enumerate(reversed(body)))
    return (10 - s % 10) % 10


def valid(code):
    return code.isdigit() and len(code) in (8, 12, 13, 14) and check_digit(code[:-1]) == int(code[-1])


def repair(raw):
    """Eine unleserliche Stelle (? oder x) ergänzen. → Liste möglicher gültiger Codes."""
    raw = raw.strip().replace(" ", "").replace("-", "").lower().replace("x", "?")
    if raw.count("?") != 1:
        return []
    return [raw.replace("?", str(d)) for d in range(10) if valid(raw.replace("?", str(d)))]


def herkunft(code):
    c = code.zfill(13)
    if c.startswith(("20", "21", "22", "23", "24", "25", "26", "27", "28", "29")):
        return ("Interner Code (2…): typisch für Waage/Frischetheke/Eigenetikett mit Gewicht oder Preis – "
                "steht in keiner Produktdatenbank. Nährwerte vom Etikett ablesen oder Lebensmittel im BLS suchen.")
    if c.startswith(("977", "978", "979")):
        return "Zeitschrift/Buch (ISSN/ISBN) – kein Lebensmittel."
    p = int(c[:3])
    if 400 <= p <= 440:
        return "GS1 Deutschland"
    if 900 <= p <= 919:
        return "GS1 Österreich"
    if 760 <= p <= 769:
        return "GS1 Schweiz"
    return None


# ----------------------------------------------------------------------------- Foto

def decode_image(path):
    """→ (codes, info). Versucht zxing-cpp, dann pyzbar; dreht das Bild bei Bedarf."""
    try:
        from PIL import Image, ImageOps
    except ImportError:
        return [], "Pillow fehlt"
    img = ImageOps.exif_transpose(Image.open(path)).convert("L")
    variants = [img, img.rotate(90, expand=True), ImageOps.autocontrast(img)]
    if max(img.size) > 2000:
        f = 2000 / max(img.size)
        variants.insert(0, img.resize((int(img.width * f), int(img.height * f))))
    try:
        import zxingcpp
        for im in variants:
            res = zxingcpp.read_barcodes(im)
            codes = [r.text for r in res if r.text.isdigit()]
            if codes:
                return codes, "zxing-cpp"
        return [], "zxing-cpp: kein Barcode erkannt"
    except ImportError:
        pass
    try:
        from pyzbar import pyzbar
        for im in variants:
            codes = [r.data.decode() for r in pyzbar.decode(im) if r.data.decode().isdigit()]
            if codes:
                return codes, "pyzbar"
        return [], "pyzbar: kein Barcode erkannt"
    except ImportError:
        pass
    return [], ("keine Barcode-Bibliothek installiert (pip install zxing-cpp). Alternative: Ziffern unter dem "
                "Strichcode vom Foto ablesen und hier eingeben – die Prüfziffer kontrolliert das Ablesen.")


# ----------------------------------------------------------------------------- Produktdaten

def fetch(url, versuche=3):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    for i in range(versuche):
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:   # Open Food Facts antwortet bei Last kurz mit 429/503
            if e.code in (429, 500, 502, 503, 504) and i < versuche - 1:
                __import__("time").sleep(2 * (i + 1))
                continue
            raise


def _num(x):
    try:
        return None if x is None or x == "" else float(x)
    except (TypeError, ValueError):
        return None


def kcal_from(n, suffix):
    v = _num(n.get("energy-kcal" + suffix))
    if v is None:
        kj = _num(n.get("energy-kj" + suffix)) or _num(n.get("energy" + suffix))
        if kj is not None:
            v = kj / 4.184
    return v


def extract(product):
    n = product.get("nutriments") or {}
    per100, portion = {}, {}
    for key, off in NUTRIENTS:
        per100[key] = kcal_from(n, "_100g") if key == "kcal" else _num(n.get(off + "_100g"))
        portion[key] = kcal_from(n, "_serving") if key == "kcal" else _num(n.get(off + "_serving"))
    per100["kj"] = _num(n.get("energy-kj_100g"))
    return {
        "ean": product.get("code"),
        "name": product.get("product_name_de") or product.get("product_name") or product.get("generic_name_de") or "?",
        "marke": (product.get("brands") or "").split(",")[0].strip(),
        "packung": product.get("quantity"),
        "portion": product.get("serving_size"),
        "portion_g": _num(product.get("serving_quantity")),
        "pro_100g": per100,
        "pro_portion": portion if any(v is not None for v in portion.values()) else None,
        "nutriscore": (product.get("nutriscore_grade") or "").upper() or None,
        "quelle": "Open Food Facts",
    }


def eigene(code, pfad):
    if not os.path.exists(pfad):
        return None
    with open(pfad, encoding="utf-8") as f:
        for r in csv.DictReader(f, delimiter=";"):
            if (r.get("ean") or "").strip() == code:
                p = {k: _num(r.get(k)) for k, _ in NUTRIENTS}
                return {"ean": code, "name": r["name"], "marke": r.get("marke") or "", "packung": None,
                        "portion": None, "portion_g": _num(r.get("portion_g")), "pro_100g": p, "pro_portion": None,
                        "nutriscore": None, "quelle": f"meine_produkte.csv ({r.get('quelle') or 'Etikett'})"}
    return None


def fmt(v, d=1):
    return "–" if v is None else (f"{v:.0f}" if d == 0 else f"{v:.{d}f}".replace(".", ","))


def to_text(r):
    p = r["pro_100g"]
    lines = [f"{r['name']}" + (f" | Marke: {r['marke']}" if r["marke"] else "") + f" | EAN {r['ean']}"
             + (f" | Packung: {r['packung']}" if r["packung"] else "") + f" | Quelle: {r['quelle']}",
             f"  pro 100 g: {fmt(p['kcal'], 0)} kcal | Eiweiß {fmt(p['eiweiss'])} g | Fett {fmt(p['fett'])} g "
             f"(gesättigt {fmt(p['gesfett'])}) | KH {fmt(p['kh'])} g (Zucker {fmt(p['zucker'])}) | "
             f"Ballaststoffe {fmt(p['ballaststoffe'])} g | Salz {fmt(p['salz'], 2)} g"]
    if r["pro_portion"]:
        q = r["pro_portion"]
        lines.append(f"  pro Portion ({r['portion'] or '?'}): {fmt(q['kcal'], 0)} kcal | Eiweiß {fmt(q['eiweiss'])} g | "
                     f"Fett {fmt(q['fett'])} g | KH {fmt(q['kh'])} g")
    if r["nutriscore"] and r["nutriscore"] not in ("UNKNOWN", "NOT-APPLICABLE"):
        lines.append(f"  Nutri-Score: {r['nutriscore']}")
    fehlend = [k for k in ("kcal", "eiweiss", "fett", "kh") if p.get(k) is None]
    if fehlend:
        lines.append(f"  ⚠ Unvollständig (fehlt: {', '.join(fehlend)}) – Etikett fotografieren und mit etikett.py erfassen")
    elif "Open Food Facts" in r["quelle"]:
        fehler, hinweise = pruefen(dict(p))
        for x in fehler:
            lines.append(f"  ⚠ Datenfehler in Open Food Facts? {x} – im Zweifel Etikett-Foto nutzen")
        for x in hinweise:
            if not x.startswith("✓") and not x.startswith("kcal aus"):
                lines.append(f"  Hinweis: {x}")
        lines.append("  (Open Food Facts ist eine Community-Datenbank: bei Rezepturänderungen kann das Etikett abweichen)")
    if p.get("kcal") is not None:
        short = (r["name"] + (" " + r["marke"] if r["marke"] else ""))[:45].replace(":", " ")
        vals = "/".join(f"{round(p[k], 2):g}" for k in ("kcal", "eiweiss", "fett", "kh", "ballaststoffe") if p.get(k) is not None)
        vals += "#" + ("Open Food Facts" if "Open Food Facts" in r["quelle"] else "eigene Produktliste")
        lines.append(f'  → für naehrwert.py: "{short}:MENGE@{vals}"' + (f"  (1 Portion = {r['portion_g']:g} g)"
                                                                       if r.get("portion_g") else ""))
    return "\n".join(lines)


def save(r, pfad):
    p = r["pro_100g"]
    row = {"ean": r["ean"], "name": r["name"], "marke": r["marke"], "portion_g": f"{r['portion_g']:g}" if r.get("portion_g") else "",
           "quelle": r["quelle"], "datum": __import__("datetime").date.today().isoformat()}
    row.update({k: "" if p.get(k) is None else f"{round(p[k], 2):g}" for k, _ in NUTRIENTS})
    return speichern(pfad, row)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("ean", nargs="?", help="EAN/GTIN, eine unleserliche Stelle als ?")
    ap.add_argument("--bild", help="Foto mit Barcode dekodieren")
    ap.add_argument("--suche", help="Produktsuche per Name bei Open Food Facts")
    ap.add_argument("--land", default="germany", help="für --suche: germany | austria | switzerland | alle")
    ap.add_argument("--limit", type=int, default=5)
    ap.add_argument("--produkte", default=os.environ.get("NAEHRWERT_PRODUKTE", "meine_produkte.csv"))
    ap.add_argument("--speichern", action="store_true", help="Treffer in meine_produkte.csv übernehmen")
    ap.add_argument("--offline", action="store_true", help="nur prüfen, keine Internetabfrage")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    if a.suche:
        params = {"search_terms": a.suche, "search_simple": 1, "action": "process", "json": 1,
                  "page_size": a.limit, "fields": FIELDS, "lc": "de"}
        if a.land != "alle":
            params.update({"tagtype_0": "countries", "tag_contains_0": "contains", "tag_0": a.land})
        try:
            data = fetch(f"{BASE}/cgi/search.pl?" + urllib.parse.urlencode(params))
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            print(f"FEHLER: Open Food Facts nicht erreichbar ({e}).")
            return 2
        res = [extract(p) for p in data.get("products", [])[:a.limit]]
        if not res:
            print("Kein Treffer. Tipp: Marke + Sorte, --land alle, oder Barcode/Etikett nutzen.")
            return 1
        print(json.dumps(res, ensure_ascii=False, indent=1) if a.json else "\n\n".join(to_text(r) for r in res))
        return 0

    codes = []
    if a.bild:
        codes, info = decode_image(a.bild)
        print(f"Foto: {', '.join(codes) if codes else 'kein Code gelesen'} ({info})")
        if not codes:
            return 1
    elif a.ean:
        raw = a.ean.strip().replace(" ", "").replace("-", "")
        if "?" in raw or "x" in raw.lower():
            codes = repair(raw)
            if len(codes) == 1:
                print(f"Unleserliche Ziffer über die Prüfziffer ergänzt: {codes[0]}")
            elif not codes:
                print("Kein gültiger Code möglich – genau eine Stelle als ? markieren und Länge prüfen (8, 12 oder 13 Ziffern).")
                return 1
            else:
                print(f"Mehrere Möglichkeiten: {', '.join(codes)}")
                return 1
        else:
            codes = [raw]
    else:
        ap.print_help()
        return 2

    rc = 0
    for code in codes:
        if not valid(code):
            n = len(code)
            soll = check_digit(code[:-1]) if code.isdigit() and n in (8, 12, 13, 14) else None
            print(f"✗ {code}: ungültig" + (f" – Prüfziffer müsste {soll} sein, eine Ziffer ist falsch abgelesen. "
                                            f"Die Ziffern nochmal vom Foto lesen (oft verwechselt: 1/7, 3/8, 5/6, 0/8)."
                                            if soll is not None else f" – {n} Ziffern (EAN hat 8 oder 13)."))
            rc = 1
            continue
        h = herkunft(code)
        print(f"✓ {code}: Prüfziffer korrekt" + (f" ({h})" if h and len(h) < 30 else ""))
        if h and len(h) >= 30:
            print(f"  {h}")
            if code.zfill(13).startswith("2"):
                continue
        r = eigene(code, a.produkte)
        if r is None and not a.offline:
            try:
                data = fetch(f"{BASE}/api/v2/product/{code}.json?fields={FIELDS}")
                if data.get("status") == 1 and data.get("product"):
                    r = extract(data["product"])
            except (urllib.error.URLError, TimeoutError, OSError) as e:
                print(f"  Open Food Facts nicht erreichbar ({e}). Web-Fetch auf {BASE}/api/v2/product/{code}.json "
                      f"versuchen oder Nährwerttabelle fotografieren.")
                rc = 2
                continue
        if r is None and a.offline:
            print("  Nicht in meine_produkte.csv (offline – Open Food Facts nicht abgefragt).")
            continue
        if r is None:
            print("  Produkt nicht gefunden (weder in meine_produkte.csv noch bei Open Food Facts). "
                  "→ Nährwerttabelle fotografieren; mit etikett.py --ean " + code + " --speichern erfassen.")
            rc = 1
            continue
        print(json.dumps(r, ensure_ascii=False, indent=1) if a.json else to_text(r))
        if a.speichern and "Open Food Facts" in r["quelle"] and r["pro_100g"].get("kcal") is not None:
            n = save(r, a.produkte)
            print(f"  Gespeichert in {a.produkte} ({n} Produkte).")
    return rc


if __name__ == "__main__":
    sys.exit(main())
