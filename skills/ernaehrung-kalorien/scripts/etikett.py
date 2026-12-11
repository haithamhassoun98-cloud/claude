#!/usr/bin/env python3
"""Nährwert-Etikett prüfen und als eigenes Produkt speichern (nur Standardbibliothek).

Claude liest die Nährwerttabelle vom Foto ab und übergibt die Zahlen hier. Das Skript prüft,
ob die abgelesenen Werte zusammenpassen (Ablesefehler wie 1,5 ↔ 15 oder kJ/kcal-Verwechslung
fallen so auf), und speichert das Produkt auf Wunsch in meine_produkte.csv, damit es später
per Name oder EAN wiedergefunden wird (naehrwert.py sucht dort automatisch).

Beispiele:
  python3 etikett.py --name "Skyr Natur" --marke Milsani --ean 4061458003181 \\
      --kj 268 --kcal 63 --fett 0.2 --gesfett 0.1 --kh 4 --zucker 4 --eiweiss 11 --salz 0.1 \\
      --portion-g 150 --speichern
  python3 etikett.py --name "Müsliriegel" --pro-portion --portion-g 25 --kcal 98 --fett 3.1 --kh 15 --eiweiss 1.6
"""
import argparse
import csv
import datetime
import os
import sys

FELDER = ["ean", "name", "marke", "kcal", "eiweiss", "fett", "kh", "zucker", "ballaststoffe", "gesfett", "salz",
          "portion_g", "quelle", "datum"]
NUTR = ["kj", "kcal", "fett", "gesfett", "kh", "zucker", "ballaststoffe", "eiweiss", "salz", "alkohol"]
KJ_PRO_KCAL = 4.184


def atwater(v):
    """Energie nach EU-Verordnung 1169/2011: Eiweiß/KH 4, Fett 9, Ballaststoffe 2, Alkohol 7 kcal/g."""
    return 4 * (v.get("eiweiss") or 0) + 4 * (v.get("kh") or 0) + 9 * (v.get("fett") or 0) \
        + 2 * (v.get("ballaststoffe") or 0) + 7 * (v.get("alkohol") or 0)


def passt(kcal, calc):
    return abs(kcal - calc) <= max(8.0, 0.10 * kcal)


def pruefen(v):
    """→ (fehler, hinweise) – fehler = sehr wahrscheinlich falsch abgelesen."""
    fehler, hinweise = [], []
    # 1) kJ ↔ kcal
    if v.get("kj") is not None and v.get("kcal") is not None:
        erwartet = v["kcal"] * KJ_PRO_KCAL
        if abs(v["kj"] - erwartet) > max(6, 0.03 * erwartet):
            if v["kcal"] > v["kj"]:
                fehler.append(f"kJ und kcal vertauscht? (kJ {v['kj']:g}, kcal {v['kcal']:g}) – "
                              f"kcal ist immer die kleinere Zahl")
                return fehler, hinweise
            else:
                fehler.append(f"kJ {v['kj']:g} passt nicht zu kcal {v['kcal']:g} (erwartet ≈ {erwartet:.0f} kJ) – "
                              f"eine der beiden Zahlen nochmal ablesen")
        else:
            hinweise.append(f"✓ kJ und kcal passen zusammen ({v['kj']:g} kJ ≈ {v['kcal']:g} kcal)")
    elif v.get("kj") is not None and v.get("kcal") is None:
        v["kcal"] = round(v["kj"] / KJ_PRO_KCAL)
        hinweise.append(f"kcal aus kJ berechnet: {v['kj']:g} kJ ÷ 4,184 = {v['kcal']:g} kcal")
    # 2) Teilmengen
    if None not in (v.get("zucker"), v.get("kh")) and v["zucker"] > v["kh"]:
        fehler.append(f"Zucker ({v['zucker']:g} g) größer als Kohlenhydrate ({v['kh']:g} g) – Zeilen vertauscht?")
    if None not in (v.get("gesfett"), v.get("fett")) and v["gesfett"] > v["fett"]:
        fehler.append(f"gesättigte Fettsäuren ({v['gesfett']:g} g) größer als Fett ({v['fett']:g} g) – Zeilen vertauscht?")
    summe = sum(v.get(k) or 0 for k in ("eiweiss", "fett", "kh", "ballaststoffe", "salz", "alkohol"))
    if summe > 102:
        fehler.append(f"Summe der Nährstoffe {summe:.0f} g > 100 g – ein Wert ist zu groß (Komma übersehen?) "
                      f"oder die Werte gelten nicht pro 100 g")
    for k in ("eiweiss", "fett", "kh", "zucker", "ballaststoffe", "gesfett", "salz"):
        if (v.get(k) or 0) > 100:
            fehler.append(f"{k} {v[k]:g} g pro 100 g ist unmöglich")
    if (v.get("salz") or 0) > 8:
        hinweise.append(f"Salz {v['salz']:g} g/100 g ist sehr hoch – stimmt nur bei Würzmitteln, Brühe, Sojasauce o. ä.")
    if v.get("kcal") is not None and v["kcal"] > 900:
        fehler.append(f"{v['kcal']:g} kcal pro 100 g ist unmöglich (reines Fett ≈ 900) – evtl. kJ statt kcal?")
    # 3) Energie aus Makros
    if v.get("kcal") is not None and all(v.get(k) is not None for k in ("eiweiss", "fett", "kh")):
        calc = atwater(v)
        if not passt(v["kcal"], calc):
            # Kommafehler-Hypothesen testen: ein Wert ×10 oder ÷10
            kandidaten = []
            for k in ("eiweiss", "fett", "kh", "ballaststoffe"):
                if not v.get(k):
                    continue
                for faktor in (0.1, 10):
                    w = dict(v)
                    w[k] = v[k] * faktor
                    if abs(v["kcal"] - atwater(w)) <= max(4.0, 0.05 * v["kcal"]) and w[k] <= 100:
                        kandidaten.append(f"{k} {v[k]:g} → {round(w[k], 2):g}")
            msg = (f"Energie passt nicht zu den Makros: angegeben {v['kcal']:.0f} kcal, aus Eiweiß/Fett/KH/Ballaststoffen "
                   f"errechnet ≈ {calc:.0f} kcal")
            if kandidaten:
                fehler.append(msg + ". Wahrscheinlicher Ablesefehler: " + " oder ".join(kandidaten))
            elif v.get("ballaststoffe") is None and calc < v["kcal"]:
                hinweise.append(msg + " – Ballaststoffe fehlen auf dem Etikett/abgelesen; oft erklärt das die Differenz")
            else:
                hinweise.append(msg + " – kann an Zuckeralkoholen (Polyole, z. B. in Proteinriegeln/zuckerfreien "
                                "Produkten), Alkohol oder Rundung liegen; Zahlen nochmal prüfen")
        else:
            hinweise.append(f"✓ Energie stimmt mit den Makros überein ({v['kcal']:.0f} kcal angegeben, ≈ {calc:.0f} errechnet)")
    return fehler, hinweise


def speichern(pfad, row):
    rows = []
    if os.path.exists(pfad):
        with open(pfad, encoding="utf-8") as f:
            rows = list(csv.DictReader(f, delimiter=";"))
    key = lambda r: (r.get("ean") or "").strip() or (r.get("name", "").lower(), (r.get("marke") or "").lower())
    rows = [r for r in rows if key(r) != key(row)]
    rows.append(row)
    with open(pfad, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FELDER, delimiter=";", extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    return len(rows)


def g(x):
    return "" if x is None else f"{round(x, 2):g}"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--name", required=True)
    ap.add_argument("--marke", default="")
    ap.add_argument("--ean", default="")
    for k in NUTR:
        ap.add_argument(f"--{k}", type=lambda s: float(s.replace(",", ".")))
    ap.add_argument("--pro-portion", action="store_true",
                    help="Werte gelten pro Portion (dann --portion-g nötig) statt pro 100 g/100 ml")
    ap.add_argument("--portion-g", type=lambda s: float(s.replace(",", ".")), help="Portionsgröße in g/ml laut Etikett")
    ap.add_argument("--quelle", default="Etikett (Foto)")
    ap.add_argument("--speichern", nargs="?", const="meine_produkte.csv", metavar="DATEI",
                    help="in meine_produkte.csv (oder DATEI) speichern/aktualisieren")
    ap.add_argument("--trotzdem", action="store_true", help="auch bei Fehlern speichern")
    a = ap.parse_args()

    v = {k: getattr(a, k) for k in NUTR}
    if a.pro_portion:
        if not a.portion_g:
            print("FEHLER: --pro-portion braucht --portion-g", file=sys.stderr)
            return 2
        f = 100 / a.portion_g
        v = {k: (None if x is None else x * f) for k, x in v.items()}
        print(f"(Portionswerte auf 100 g umgerechnet: × {f:.3g})")
    if v.get("kcal") is None and v.get("kj") is None:
        print("FEHLER: Energie fehlt (--kcal oder --kj)", file=sys.stderr)
        return 2

    fehler, hinweise = pruefen(v)
    if a.ean:
        from barcode import valid
        a.ean = a.ean.replace(" ", "")
        if not valid(a.ean):
            fehler.append(f"EAN {a.ean} hat eine falsche Prüfziffer – Ziffern unter dem Strichcode nochmal ablesen")
    print(f"{a.name}" + (f" ({a.marke})" if a.marke else "") + (f" · EAN {a.ean}" if a.ean else ""))
    print(f"pro 100 g: {v['kcal']:.0f} kcal · Eiweiß {g(v['eiweiss'])} g · Fett {g(v['fett'])} g "
          f"(davon gesättigt {g(v['gesfett'])}) · KH {g(v['kh'])} g (davon Zucker {g(v['zucker'])}) · "
          f"Ballaststoffe {g(v['ballaststoffe']) or '–'} g · Salz {g(v['salz']) or '–'} g")
    if a.portion_g:
        p = a.portion_g / 100
        print(f"pro Portion ({a.portion_g:g} g): {v['kcal'] * p:.0f} kcal · Eiweiß {(v['eiweiss'] or 0) * p:.1f} g · "
              f"Fett {(v['fett'] or 0) * p:.1f} g · KH {(v['kh'] or 0) * p:.1f} g")
    for x in fehler:
        print(f"⚠ {x}")
    for x in hinweise:
        print(f"  {x}")
    status = "FEHLER – bitte die markierten Werte auf dem Foto nochmal prüfen" if fehler else "OK"
    print(f"Prüfung: {status}")

    vals = "/".join(f"{round(v[k], 2):g}" for k in ("kcal", "eiweiss", "fett", "kh", "ballaststoffe") if v.get(k) is not None)
    if fehler:
        print("→ Erst korrigieren, dann rechnen (keine Rechenzeile bei Fehlern).")
    else:
        print(f'→ für naehrwert.py: "{a.name}{(" " + a.marke) if a.marke else ""}:MENGE@{vals}#Etikett"')

    if a.speichern:
        if fehler and not a.trotzdem:
            print("Nicht gespeichert (Fehler). Werte korrigieren oder mit --trotzdem speichern.")
            return 1
        row = {"ean": a.ean, "name": a.name, "marke": a.marke, "portion_g": g(a.portion_g), "quelle": a.quelle,
               "datum": datetime.date.today().isoformat()}
        row.update({k: g(None if v.get(k) is None else round(v[k], 2))
                    for k in ("kcal", "eiweiss", "fett", "kh", "zucker", "ballaststoffe", "gesfett", "salz")})
        n = speichern(a.speichern, row)
        print(f"Gespeichert in {a.speichern} ({n} Produkte). naehrwert.py findet es jetzt per Name"
              + (" oder EAN." if a.ean else "."))
    return 1 if fehler else 0


if __name__ == "__main__":
    sys.exit(main())
