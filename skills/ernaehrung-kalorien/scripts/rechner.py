#!/usr/bin/env python3
"""Nährwert-Rechner.

1) Mahlzeit/Tag summieren – JSON-Liste über stdin (Werte pro 100 g):
   python3 rechner.py < posten.json
   [{"name": "...", "gramm": 150, "kcal": 54, "eiweiss": 0.3, "fett": 0.2, "kh": 12,
     "ballaststoffe": 2, "quelle": "Richtwert"}, ...]
   Optional statt "gramm": "ml" (wird 1:1 wie Gramm behandelt; Dichte bei Bedarf vorher umrechnen).
   Für ganze Portionen (Gerichte, Café-Getränke): {"name": "Döner", "portion": "1 Stück", "kcal": 750, ...}
   – dann gelten die Werte für die ganze Portion, nicht pro 100 g.

2) Tagesbedarf (Mifflin-St-Jeor × PAL):
   python3 rechner.py bedarf --geschlecht w --alter 32 --gewicht 68 --groesse 170 --pal 1.5 --ziel abnehmen
"""
import argparse
import json
import sys

KEYS = ["kcal", "eiweiss", "fett", "kh", "ballaststoffe"]


def r(v, kcal=False):
    if kcal:
        return f"{v:.0f}"
    return f"{v:.1f}" if abs(v) < 10 else f"{v:.0f}"


def summe(items):
    rows, total = [], {k: 0.0 for k in KEYS}
    for it in items:
        if "portion" in it and "gramm" not in it and "ml" not in it:
            vals = {k: float(it.get(k) or 0) for k in KEYS}
            menge = str(it["portion"])
        else:
            g = float(it.get("gramm", it.get("ml", 0)))
            vals = {k: float(it.get(k) or 0) * g / 100 for k in KEYS}
            unit = "ml" if "ml" in it and "gramm" not in it else "g"
            menge = f"{g:.0f} {unit}"
        for k in KEYS:
            total[k] += vals[k]
        rows.append((it.get("name", "?"), menge, vals, it.get("quelle", "")))

    out = ["| Lebensmittel | Menge | kcal | Eiweiß (g) | Fett (g) | KH (g) | Ballaststoffe (g) | Quelle |",
           "|---|---|---:|---:|---:|---:|---:|---|"]
    for name, menge, v, q in rows:
        out.append(f"| {name} | {menge} | {r(v['kcal'], True)} | {r(v['eiweiss'])} | {r(v['fett'])} | "
                   f"{r(v['kh'])} | {r(v['ballaststoffe'])} | {q} |")
    out.append(f"| **Summe** | | **{r(total['kcal'], True)}** | **{r(total['eiweiss'])}** | **{r(total['fett'])}** | "
               f"**{r(total['kh'])}** | **{r(total['ballaststoffe'])}** | |")

    makro_kcal = 4 * total["eiweiss"] + 4 * total["kh"] + 9 * total["fett"]
    if makro_kcal > 0:
        out.append("")
        out.append(f"Energieverteilung: Eiweiß {4*total['eiweiss']/makro_kcal:.0%} · "
                   f"KH {4*total['kh']/makro_kcal:.0%} · Fett {9*total['fett']/makro_kcal:.0%}")
    return "\n".join(out)


def bedarf(a):
    s = 5 if a.geschlecht.lower().startswith("m") else -161
    grund = 10 * a.gewicht + 6.25 * a.groesse - 5 * a.alter + s
    gesamt = grund * a.pal
    faktor = {"abnehmen": 0.8, "halten": 1.0, "aufbauen": 1.1}[a.ziel]
    ziel = gesamt * faktor
    minimum = 1500 if s == 5 else 1200
    hinweis = ""
    if ziel < minimum:
        hinweis = f"\n⚠ Ziel liegt unter {minimum} kcal – auf {minimum} kcal angehoben; ärztliche Begleitung empfohlen."
        ziel = minimum
    eiw_lo, eiw_hi = (1.6, 2.2) if a.ziel != "halten" else (0.8, 1.6)
    return (f"Grundumsatz (Mifflin-St-Jeor): {grund:.0f} kcal\n"
            f"Gesamtumsatz (PAL {a.pal}): {gesamt:.0f} kcal\n"
            f"Zielzufuhr ({a.ziel}): {ziel:.0f} kcal{hinweis}\n"
            f"Eiweiß: {eiw_lo*a.gewicht:.0f}–{eiw_hi*a.gewicht:.0f} g/Tag ({eiw_lo}–{eiw_hi} g/kg)")


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "bedarf":
        ap = argparse.ArgumentParser()
        ap.add_argument("cmd")
        ap.add_argument("--geschlecht", required=True, help="m oder w")
        ap.add_argument("--alter", type=float, required=True)
        ap.add_argument("--gewicht", type=float, required=True, help="kg")
        ap.add_argument("--groesse", type=float, required=True, help="cm")
        ap.add_argument("--pal", type=float, default=1.4)
        ap.add_argument("--ziel", choices=["abnehmen", "halten", "aufbauen"], default="halten")
        print(bedarf(ap.parse_args()))
        return
    data = sys.stdin.read().strip()
    if not data:
        print(__doc__)
        sys.exit(1)
    print(summe(json.loads(data)))


if __name__ == "__main__":
    main()
