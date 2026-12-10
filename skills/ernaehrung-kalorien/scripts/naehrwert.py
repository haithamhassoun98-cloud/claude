#!/usr/bin/env python3
"""Nährwert-Werkzeug für den DACH-Raum (nur Python-Standardbibliothek).

Befehle
  mahlzeit POSTEN... ("#Frühstück" als Posten startet eine neue Mahlzeit mit Zwischensumme) [--ke] [--bs] [--ziel-kcal N] [--ziel-eiweiss N] [--bisher-kcal N] [--bisher-eiweiss N]
                     [--json] [--log MAHLZEIT [--datum JJJJ-MM-TT]]
      POSTEN = "Lebensmittel:Menge" – Menge frei: 150g, 0,3 l, 2, 2 Stück, 1 groß, 3 Scheiben, 1 EL, 1 Halbe, ½ …
      Eigene Werte (Etikett / Open Food Facts) pro 100 g:  "Milsani Skyr:250g@63/11/0.2/4"   (kcal/Eiweiß/Fett/KH[/Ballaststoffe])
      Eigene Werte für die ganze Portion:                  "Pizza vom Italiener:1=850-1000/35/30/110"
  suche BEGRIFF [--limit 8]                   Lebensmittel/Gerichte finden (Synonyme, AT/CH-Begriffe, Tippfehler)
  ranking --nach eiweiss|eiweiss_pro_100kcal|ballaststoffe|kcal_niedrig [--kategorie TEXT] [--top 15]
  rest --kcal N [--eiweiss N] [--top 12]      Was passt noch ins Tagesbudget? (eiweißreiche Vorschläge)
  bedarf --gewicht KG [--geschlecht m|w --alter J --groesse CM] [--pal 1.4] [--ziel abnehmen|halten|aufbauen]
         [--sport kraft|ausdauer|keiner]       (nur --gewicht → nur Eiweißbedarf)
  tag PROTOKOLL.csv [--ziel-kcal N] [--ziel-eiweiss N]   Tages-/Wochenauswertung eines Protokolls (aus --log)
"""
import argparse
import csv
import difflib
import json
import math
import os
import re
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "..", "data")
KEYS = ["kcal", "eiweiss", "fett", "kh", "ballaststoffe"]

# ----------------------------------------------------------------------------- Normalisierung

def norm(s):
    s = s.lower().replace("ä", "ae").replace("ö", "oe").replace("ü", "ue").replace("ß", "ss")
    s = s.replace("é", "e").replace("è", "e").replace("ê", "e").replace("â", "a")
    s = re.sub(r"[^a-z0-9%]+", " ", s)
    return " ".join(s.split())


def num(s):
    return float(str(s).replace(",", ".")) if str(s).strip() not in ("", "–", "-") else 0.0


# ----------------------------------------------------------------------------- Daten laden

class DB:
    def __init__(self):
        self.items = []          # dicts
        self.index = {}          # key -> (tier, item)
        self.meta = {}           # key -> {"ambig": bool, "unit": str|None}
        self.portions = defaultdict(dict)
        for r in csv.DictReader(open(os.path.join(DATA, "lebensmittel.csv"), encoding="utf-8"), delimiter=";"):
            it = {"typ": "lm", "name": r["name"], "kategorie": r["kategorie"], "einheit": r["einheit"],
                  "syn": [s for s in r["synonyme"].split(",") if s.strip()]}
            for k in KEYS:
                it[k] = num(r[k])
            self._add(it)
        for r in csv.DictReader(open(os.path.join(DATA, "gerichte.csv"), encoding="utf-8"), delimiter=";"):
            lo, hi = num(r["kcal_min"]), num(r["kcal_max"])
            it = {"typ": "gericht", "name": r["name"], "kategorie": r["kategorie"], "portion": r["portion"],
                  "kcal_min": lo, "kcal_max": hi, "kcal": (lo + hi) / 2, "eiweiss": num(r["eiweiss"]),
                  "fett": num(r["fett"]), "kh": num(r["kh"]), "ballaststoffe": 0.0,
                  "syn": [s for s in r["synonyme"].split(",") if s.strip()]}
            self._add(it)
        for r in csv.DictReader(open(os.path.join(DATA, "portionen.csv"), encoding="utf-8"), delimiter=";"):
            self.portions[r["name"]][r["einheit"]] = num(r["gramm"])

    def _add(self, it):
        self.items.append(it)
        explicit = [it["name"]] + [p.strip() for p in it["name"].split(" / ")]
        for syn in it["syn"]:
            syn = syn.strip()
            ambig = syn.startswith("?")
            syn = syn.lstrip("?")
            unit = None
            if "#" in syn:
                syn, unit = syn.split("#", 1)
            explicit.append(syn)
            if ambig or unit:
                self.meta[norm(syn)] = {"ambig": ambig, "unit": unit}
        derived = []
        for k in explicit:
            base = re.sub(r"\s*\(.*?\)", "", k).strip()
            derived += [base, base.split(",")[0]]
        for tier, keys in ((1, explicit), (2, derived)):
            for k in keys:
                nk = norm(k)
                if nk and (nk not in self.index or self.index[nk][0] > tier):
                    self.index[nk] = (tier, it)

    # -- Suche -------------------------------------------------------------
    def lookup(self, query):
        """-> (score, item, meta). meta: exact/ambig/unit/brand_stripped"""
        q = norm(query)
        if q in self.index:
            m = dict(self.meta.get(q, {}))
            m["exact"] = True
            return 1.0, self.index[q][1], m
        res = self.find(query, 1)
        if res and res[0][0] >= 0.85:
            return res[0][0], res[0][1], {"exact": False}
        stripped = strip_brands(q)
        if stripped and stripped != q:
            if stripped in self.index:
                return 0.9, self.index[stripped][1], {"exact": False, "brand": True}
            res2 = self.find(stripped, 1)
            if res2 and res2[0][0] >= 0.75:
                return res2[0][0], res2[0][1], {"exact": False, "brand": True}
        if res:
            return res[0][0], res[0][1], {"exact": False}
        return 0, None, {}

    def find(self, query, limit=6):
        q = norm(query)
        if q in self.index:
            return [(1.0, self.index[q][1])]
        qt = q.split()
        scored = {}
        for key, (tier, it) in self.index.items():
            kt = key.split()
            hits = sum(1 for a in qt if any(tok_match(a, b) for b in kt))
            cover = hits / len(qt)
            ratio = difflib.SequenceMatcher(None, q, key).ratio()
            score = 0.6 * cover + 0.4 * ratio - (0.05 if tier == 2 else 0) - 0.02 * max(0, len(kt) - len(qt))
            if cover == 1.0:
                score += 0.2
            if score > scored.get(id(it), (0, None))[0]:
                scored[id(it)] = (score, it)
        best = sorted(scored.values(), key=lambda x: -x[0])[:limit]
        return best


BRANDS = ["milbona", "milsani", "ja", "gut guenstig", "gut und guenstig", "k classic", "k bio", "sportness", "rewe",
          "beste wahl", "edeka", "alnatura", "dmbio", "dm", "ehrmann", "mueller", "weihenstephan", "oatly", "alpro",
          "lidl", "aldi", "kaufland", "rossmann", "enerbio", "golden seafood", "chef select", "crownfield", "s budget",
          "spar", "clever", "m budget", "m classic", "migros", "coop", "prix garantie", "naturaplan", "barilla",
          "dr oetker", "oetker", "haribo", "lindt", "milka", "ritter sport", "kelloggs", "koelln", "seitenbacher",
          "andechser", "arla", "exquisa", "philadelphia", "rama", "landliebe", "bauer", "zott", "danone", "alpenmark",
          "gutes land", "mibell", "deluxe", "vemondo", "pilos", "dulano", "solevita", "freeway", "golden", "bio",
          "high protein", "protein", "von", "vom", "der", "die", "das", "mit", "von dm", "natur"]


def strip_brands(q):
    t = " " + q + " "
    for b in sorted(BRANDS, key=len, reverse=True):
        if b in ("protein", "high protein", "natur"):
            continue
        t = t.replace(" " + b + " ", " ")
    return " ".join(t.split())


def tok_match(a, b):
    if a == b:
        return True
    if min(len(a), len(b)) >= 4 and (a.startswith(b) or b.startswith(a)) and abs(len(a) - len(b)) <= 3:
        return True
    return False


# ----------------------------------------------------------------------------- Mengen

UNIT_ALIASES = {
    "stück": ["stueck", "stuecke", "stk", "st", "x", "stueckchen"],
    "scheibe": ["scheibe", "scheiben", "scheibchen", "slice"],
    "el": ["el", "essloeffel", "essl", "loeffel"],
    "tl": ["tl", "teeloeffel", "teel"],
    "glas": ["glas", "glaeser", "glaserl"],
    "becher": ["becher", "pott", "mug"],
    "tasse": ["tasse", "tassen", "haferl"],
    "flasche": ["flasche", "flaschen", "fl"],
    "dose": ["dose", "dosen", "can"],
    "packung": ["packung", "packungen", "pck", "pkg", "pack", "beutel", "tuete"],
    "portion": ["portion", "portionen", "port", "teller"],
    "kugel": ["kugel", "kugeln"],
    "handvoll": ["handvoll", "hand"],
    "zehe": ["zehe", "zehen"],
    "riegel": ["riegel"],
    "tafel": ["tafel", "tafeln"],
    "schale": ["schale", "schalen", "schuessel"],
    "klein": ["klein", "kleine", "kleiner", "kleines", "kleinen"],
    "mittel": ["mittel", "mittlere", "mittlerer", "mittleres", "mittelgross", "mittelgrosse", "normal", "normale"],
    "groß": ["gross", "grosse", "grosser", "grosses", "grossen"],
    "xl": ["xl", "riesig"],
    "halbe": ["halbe"],
    "maß": ["mass", "masse", "mass bier"],
    "paar": ["paar"],
    "schuss": ["schuss", "spritzer"],
    "prise": ["prise"],
    "kopf": ["kopf"],
    "halbes": ["halbes"],
    "scoop": ["scoop", "scoops", "messloeffel"],
    "shot": ["shot", "shots", "stamperl", "kurzer", "pinnchen"],
    "doppelter": ["doppelter"],
    "achtel": ["achtel", "achterl"],
    "viertel": ["viertel", "viertele", "vierterl"],
    "seidel": ["seidel"], "krügerl": ["kruegerl"], "stange": ["stange"], "schoppen": ["schoppen"],
}
ALIAS = {a: u for u, al in UNIT_ALIASES.items() for a in al + [norm(u)]}
MASS = {"g": 1, "gr": 1, "gramm": 1, "kg": 1000, "ml": 1, "l": 1000, "liter": 1000, "cl": 10, "dl": 100}
WORDS = {"ein": 1, "eine": 1, "einen": 1, "eins": 1, "einer": 1, "zwei": 2, "drei": 3, "vier": 4, "fuenf": 5,
         "sechs": 6, "sieben": 7, "acht": 8, "zehn": 10, "halb": 0.5, "halber": 0.5, "ein halb": 0.5, "anderthalb": 1.5,
         "eineinhalb": 1.5}

# Unsicherheit (relative Abweichung, 1 Standardabw. grob)
U_GRAMM, U_STUECK, U_GENERISCH, U_RICHTWERT, U_ETIKETT, U_KATEGORIE = 0.05, 0.20, 0.35, 0.10, 0.03, 0.20


def parse_amount(s):
    """-> (zahl, einheit|None, ist_masse) ; einheit normalisiert."""
    raw = s.strip()
    pre = re.sub(r"(\d),(\d)", r"\1.\2", raw.replace("½", " 0.5 ").replace("¼", " 0.25 ").replace("¾", " 0.75 "))
    m0 = re.match(r"^\s*(\d+(?:\.\d+)?)\s*(.*)$", pre)
    t = (m0.group(1) + " " + norm(m0.group(2))).strip() if m0 else norm(pre)
    m = re.match(r"^(\d+)\s*/\s*(\d+)", raw.strip())
    n = None
    if m:
        n = float(m.group(1)) / float(m.group(2))
        t = norm(raw[m.end():])
    else:
        m = re.match(r"^(\d+(?:\.\d+)?)\s*(.*)$", t)
        if m:
            n, t = float(m.group(1)), m.group(2).strip()
        else:
            for w in sorted(WORDS, key=len, reverse=True):
                if t == w or t.startswith(w + " "):
                    n, t = WORDS[w], t[len(w):].strip()
                    break
    if t in ("", "x"):
        return (n if n is not None else 1.0), None, False
    first = t.split()[0]
    if first in MASS:
        vol = first in ("ml", "l", "liter", "cl", "dl")
        return (n if n is not None else 1.0) * MASS[first], ("ml" if vol else "g"), True
    if t in ALIAS:
        return (n if n is not None else 1.0), ALIAS[t], False
    if first in ALIAS:
        return (n if n is not None else 1.0), ALIAS[first], False
    return (n if n is not None else 1.0), "?" + t, False


LABEL = {"stück": ("Stück", "Stück"), "scheibe": ("Scheibe", "Scheiben"), "el": ("EL", "EL"), "tl": ("TL", "TL"),
         "glas": ("Glas", "Gläser"), "becher": ("Becher", "Becher"), "tasse": ("Tasse", "Tassen"),
         "flasche": ("Flasche", "Flaschen"), "dose": ("Dose", "Dosen"), "packung": ("Packung", "Packungen"),
         "portion": ("Portion", "Portionen"), "kugel": ("Kugel", "Kugeln"), "handvoll": ("Handvoll", "Handvoll"),
         "zehe": ("Zehe", "Zehen"), "riegel": ("Riegel", "Riegel"), "tafel": ("Tafel", "Tafeln"),
         "schale": ("Schale", "Schalen"), "klein": ("klein", "klein"), "mittel": ("mittel", "mittel"),
         "groß": ("groß", "groß"), "halbe": ("Halbe", "Halbe"), "maß": ("Maß", "Maß"), "paar": ("Paar", "Paar"),
         "halbes": ("halbes", "halbe"), "shot": ("Shot", "Shots"), "scoop": ("Scoop", "Scoops"),
         "viertel": ("Viertel", "Viertel"), "achtel": ("Achterl", "Achterl"), "krügerl": ("Krügerl", "Krügerl"),
         "seidel": ("Seidl", "Seidl"), "stange": ("Stange", "Stangen"), "schoppen": ("Schoppen", "Schoppen"),
         "doppelter": ("Doppelter", "Doppelte"), "teller": ("Teller", "Teller")}


def lab(unit, n):
    a, b = LABEL.get(unit, (unit, unit))
    return a if n == 1 else b


def grams_for(db, it, n, unit):
    """-> (gramm, beschreibung, unsicherheit) oder Fehlertext."""
    p = db.portions.get(it["name"], {})
    gen = db.portions.get("*", {})
    u_label = it["einheit"] if it.get("einheit") == "ml" else "g"
    def fmt(g):
        return f"{g:.0f} {u_label}"
    if unit in ("g", "ml"):
        return n, f"{n:.0f} {unit}", U_GRAMM
    if unit is None:
        if n >= 10:
            return n, f"{fmt(n)} (Zahl als {u_label} gedeutet)", U_GRAMM * 2
        for u in ("stück", "mittel"):
            if u in p:
                if u_label == "ml":
                    return n * p[u], f"{n:g} × {p[u]:g} ml = {fmt(n * p[u])}", U_STUECK
                return n * p[u], f"{n:g} Stück ≈ {fmt(n * p[u])}", U_STUECK
        if "portion" in p:
            return n * p["portion"], f"{n:g} Portion ≈ {fmt(n * p['portion'])}", U_STUECK
        return n * gen["portion"], f"{n:g} Portion ≈ {fmt(n * gen['portion'])} (Standardportion)", U_GENERISCH
    if unit.startswith("?"):
        return f"Einheit '{unit[1:]}' unbekannt"
    if unit in p:
        return n * p[unit], f"{n:g} {lab(unit, n)} ≈ {fmt(n * p[unit])}", U_STUECK
    if unit in ("klein", "groß", "xl", "mittel") and "stück" in p:
        f = {"klein": 0.75, "mittel": 1.0, "groß": 1.3, "xl": 1.5}[unit]
        return n * p["stück"] * f, f"{n:g} {lab(unit, n)} ≈ {fmt(n * p['stück'] * f)}", U_STUECK + 0.05
    if unit == "stück" and "mittel" in p:
        return n * p["mittel"], f"{n:g} Stück ≈ {fmt(n * p['mittel'])}", U_STUECK
    if unit in ("halbe",):
        return n * 500, f"{n:g} Halbe ≈ {fmt(n * 500)}", U_GRAMM
    if unit in ("maß",):
        return n * 1000, f"{n:g} Maß ≈ {fmt(n * 1000)}", U_GRAMM
    if unit in gen:
        return n * gen[unit], f"{n:g} {lab(unit, n)} ≈ {fmt(n * gen[unit])} (allg. Maß)", U_GENERISCH
    return f"keine Gramm-Angabe für '{unit}' bei {it['name']} – bitte in g angeben"


# ----------------------------------------------------------------------------- mahlzeit

def parse_posten(s):
    custom = None
    m = re.match(r"^(.*?)([@=])\s*([\d.,\-–/ ]+)$", s)
    if m:
        s, mode, vals = m.group(1), m.group(2), m.group(3)
        parts = [v.strip() for v in vals.split("/")]
        kc = parts[0].replace("–", "-")
        if "-" in kc and not kc.startswith("-"):
            lo, hi = [num(x) for x in kc.split("-", 1)]
        else:
            lo = hi = num(kc)
        nums = [num(x) for x in parts[1:]] + [0.0] * 4
        custom = {"mode": mode, "kcal_min": lo, "kcal_max": hi, "kcal": (lo + hi) / 2,
                  "eiweiss": nums[0], "fett": nums[1], "kh": nums[2], "ballaststoffe": nums[3]}
    if ":" in s:
        name, menge = s.rsplit(":", 1)
    else:
        name, menge = s, ""
    return name.strip(), menge.strip(), custom


def calc_item(db, posten):
    name, menge, custom = parse_posten(posten)
    if not menge:
        m = re.match(r"^(\d+(?:[.,]\d+)?|½|a|an|oa|ein|eine|einen|zwei|drei|vier|fünf|sechs)\s+(.+)$", name.strip(), re.I)
        if m:
            w = m.group(1).lower()
            menge = "1" if w in ("a", "an", "oa") else w
            name = m.group(2)
            if not custom:
                # "2 Scheiben Brot" / "1 EL Öl" / "3 kleine Kartoffeln": Einheit am Namensanfang
                m2 = re.match(r"^(\S+)\s+(.+)$", name)
                if m2 and norm(m2.group(1)) in ALIAS and db.lookup(m2.group(2))[1] is not None:
                    menge, name = menge + " " + m2.group(1), m2.group(2)
    n, unit, _ = parse_amount(menge) if menge else (1.0, None, False)
    row = {"eingabe": posten, "name": name}
    if custom and custom["mode"] == "=":
        vals = {k: custom[k] * n for k in KEYS}
        if custom["kcal_max"] > custom["kcal_min"]:
            vals["kcal_min"], vals["kcal_max"] = custom["kcal_min"] * n, custom["kcal_max"] * n
        dev = (custom["kcal_max"] - custom["kcal_min"]) / 2 * n or vals["kcal"] * 0.15
        row.update(vals, menge=f"{n:g} Portion", quelle="eigene Schätzung", dev=dev)
        return row
    if custom and custom["mode"] == "@":
        it = {"name": name, "einheit": "g", "typ": "lm"}
        if unit not in ("g", "ml", None):
            for cand in [name] + name.split()[::-1]:
                sc, f, _m = db.lookup(cand)
                if f is not None and sc >= 0.8 and f["typ"] == "lm" and unit in db.portions.get(f["name"], {}):
                    it = dict(it, name=f["name"])
                    break
        r = grams_for(db, it, n, unit)
        if isinstance(r, str):
            row["fehler"] = r
            return row
        g, desc, u = r
        vals = {k: custom[k] * g / 100 for k in KEYS}
        row.update(vals, menge=desc, quelle="Etikett/OFF/eigene Werte", dev=vals["kcal"] * math.hypot(u, U_ETIKETT), gramm=g)
        row["name"] = name
        return row
    score, it, meta = db.lookup(name)
    if it is None or score < 0.62:
        row["fehler"] = "nicht gefunden"
        row["vorschlaege"] = [i["name"] for sc, i in db.find(name, 5) if sc >= 0.45]
        return row
    exact = meta.get("exact")
    row["anzeige"] = it["name"] if (norm(name) == norm(it["name"]) or not exact) else f"{name.strip()} ({re.sub(r' [(][^()]*[)]$', '', it['name']) or it['name']})"
    row["name"] = it["name"]
    row["eingabe_name"] = name
    row["treffer_unsicher"] = not exact
    row["mehrdeutig"] = meta.get("ambig", False)
    row["marke"] = meta.get("brand", False)
    if unit is None and meta.get("unit"):
        unit = meta["unit"]
    if it["typ"] == "gericht":
        if unit in ("g", "ml"):
            row["fehler"] = f"'{it['name']}' ist als ganze Portion ({it['portion']}) hinterlegt – Anzahl statt Gramm angeben"
            return row
        k = n
        vals = {kk: it[kk] * k for kk in KEYS}
        vals["kcal_min"], vals["kcal_max"] = it["kcal_min"] * k, it["kcal_max"] * k
        row.update(vals, menge=(it["portion"] if k == 1 else f"{k:g} × {it['portion']}"), quelle="Gericht-Schätzung",
                   dev=(it["kcal_max"] - it["kcal_min"]) / 2 * k)
        return row
    r = grams_for(db, it, n, unit)
    if isinstance(r, str):
        row["fehler"] = r
        return row
    g, desc, u = r
    vals = {k: it[k] * g / 100 for k in KEYS}
    data_u = U_KATEGORIE if row["marke"] else U_RICHTWERT
    row.update(vals, menge=desc, quelle="Kategoriewert" if row["marke"] else "Richtwert",
               dev=vals["kcal"] * math.hypot(u, data_u), gramm=g)
    return row


def r1(v):
    return f"{v:.1f}" if abs(v) < 10 else f"{v:.0f}"


def table(rows, a, title=None):
    head = ["Lebensmittel", "Menge", "kcal", "Eiweiß", "Fett", "KH"]
    if a.bs:
        head.append("Ballastst.")
    if a.ke:
        head.append("KE")
    head.append("Quelle")
    out = []
    if title:
        out.append(f"**{title}**\n")
    out += ["| " + " | ".join(head) + " |", "|" + "|".join(["---", "---"] + ["---:"] * (len(head) - 3) + ["---"]) + "|"]
    for r in rows:
        kc = f"{r['kcal']:.0f}"
        if "kcal_min" in r:
            kc += f" ({r['kcal_min']:.0f}–{r['kcal_max']:.0f})"
        name = r.get("anzeige", r["name"]) + (" ❓" if r.get("treffer_unsicher") or r.get("mehrdeutig") else "")
        cells = [name, r["menge"], kc, r1(r["eiweiss"]) + " g", r1(r["fett"]) + " g", r1(r["kh"]) + " g"]
        if a.bs:
            cells.append(r1(r["ballaststoffe"]) + " g")
        if a.ke:
            cells.append(f"{r['kh'] / 10:.1f}")
        cells.append(r["quelle"])
        out.append("| " + " | ".join(cells) + " |")
    tot = {k: sum(r[k] for r in rows) for k in KEYS}
    cells = ["**Summe**", "", f"**{tot['kcal']:.0f}**", f"**{r1(tot['eiweiss'])} g**", f"**{r1(tot['fett'])} g**",
             f"**{r1(tot['kh'])} g**"]
    if a.bs:
        cells.append(f"**{r1(tot['ballaststoffe'])} g**")
    if a.ke:
        cells.append(f"**{tot['kh'] / 10:.1f}**")
    cells.append("")
    out.append("| " + " | ".join(cells) + " |")
    return "\n".join(out), tot


def spanne(rows, key):
    """Absolute Spanne für einen Nährstoff: relative kcal-Unsicherheit je Posten auf den Nährstoff übertragen."""
    var = 0.0
    for r in rows:
        rel = r["dev"] / r["kcal"] if r["kcal"] else 0.25
        var += (r[key] * rel) ** 2
    return math.sqrt(var)


def cmd_mahlzeit(db, a):
    groups, cur = [], [None, []]
    for p in a.posten:
        if p.strip().startswith("#"):
            if cur[1] or cur[0]:
                groups.append(cur)
            cur = [p.strip().lstrip("#").strip(), []]
        else:
            cur[1].append(p)
    groups.append(cur)
    all_ok, all_bad = [], []
    for title, posten in groups:
        rows = [calc_item(db, p) for p in posten]
        for r in rows:
            r["mahlzeit"] = title or (a.log or "")
        all_ok += [r for r in rows if "fehler" not in r]
        all_bad += [r for r in rows if "fehler" in r]
    if a.json:
        print(json.dumps(all_ok + all_bad, ensure_ascii=False, indent=2))
        return 3 if all_bad else 0
    multi = len([g for g in groups if g[1]]) > 1
    for title, _ in groups:
        rows = [r for r in all_ok if r["mahlzeit"] == (title or (a.log or ""))]
        if not rows:
            continue
        txt, tot = table(rows, a, title if multi or title else None)
        print(txt)
        if multi:
            d = math.sqrt(sum(r["dev"] ** 2 for r in rows))
            rnd = lambda x: int(round(x / 10.0) * 10)
            print(f"\nSpanne {title}: ca. {rnd(max(0, tot['kcal'] - d))}–{rnd(tot['kcal'] + d)} kcal\n")
    tot = {k: sum(r[k] for r in all_ok) for k in KEYS}
    dev = math.sqrt(sum(r["dev"] ** 2 for r in all_ok))
    rnd = lambda x: int(round(x / 10.0) * 10)
    print()
    if multi:
        print(f"**Gesamt: {tot['kcal']:.0f} kcal · Eiweiß {tot['eiweiss']:.0f} g · Fett {tot['fett']:.0f} g · KH {tot['kh']:.0f} g**")
    de, dk = spanne(all_ok, "eiweiss"), spanne(all_ok, "kh")
    print(f"Realistische Spanne: ca. {rnd(max(0, tot['kcal'] - dev))}–{rnd(tot['kcal'] + dev)} kcal · "
          f"Eiweiß {max(0, tot['eiweiss'] - de):.0f}–{tot['eiweiss'] + de:.0f} g · KH {max(0, tot['kh'] - dk):.0f}–{tot['kh'] + dk:.0f} g")
    mk = 4 * tot["eiweiss"] + 4 * tot["kh"] + 9 * tot["fett"]
    if mk > 0:
        print(f"Energieverteilung: Eiweiß {4 * tot['eiweiss'] / mk:.0%} · KH {4 * tot['kh'] / mk:.0%} · Fett {9 * tot['fett'] / mk:.0%}")
    if a.ke:
        print(f"Kohlenhydrate: {tot['kh']:.0f} g = {tot['kh'] / 10:.1f} KE (Spanne {max(0, tot['kh'] - dk) / 10:.1f}–{(tot['kh'] + dk) / 10:.1f} KE)"
              f" = {tot['kh'] / 12:.1f} BE (12 g)")
        top = sorted(all_ok, key=lambda r: -(r["kh"] * (r["dev"] / r["kcal"] if r["kcal"] else 0.25)))[:2]
        if top and dk > 3:
            print("Größte KE-Unsicherheit: " + ", ".join(f"{r.get('anzeige', r['name'])} ({r['menge']})" for r in top))
    if a.ziel_kcal:
        bis = (a.bisher_kcal or 0) + tot["kcal"]
        lo_b, hi_b = (a.bisher_kcal or 0) + max(0, tot["kcal"] - dev), (a.bisher_kcal or 0) + tot["kcal"] + dev
        print(f"Tag bisher inkl. dieser Posten: {bis:.0f} kcal (ca. {rnd(lo_b)}–{rnd(hi_b)}) von {a.ziel_kcal:.0f} "
              f"→ Rest {a.ziel_kcal - bis:.0f} kcal" + (" (Ziel liegt innerhalb der Schätz-Unsicherheit)" if lo_b <= a.ziel_kcal <= hi_b else ""))
    if a.ziel_eiweiss:
        bis = (a.bisher_eiweiss or 0) + tot["eiweiss"]
        print(f"Eiweiß bisher: {bis:.0f} g von {a.ziel_eiweiss:.0f} g → Rest {a.ziel_eiweiss - bis:.0f} g")
    for r in all_ok:
        if r.get("marke"):
            print(f"❓ '{r['eingabe_name']}': Marke nicht in der Datenbank – Kategoriewert '{r['name']}' verwendet. "
                  f"Genauer: off_lookup.py oder Etikettwerte (@).")
        elif r.get("mehrdeutig"):
            print(f"❓ '{r['eingabe_name']}' ist mehrdeutig – als '{r['name']}' gerechnet. Annahme nennen oder genauer angeben.")
        elif r.get("treffer_unsicher"):
            print(f"❓ '{r['eingabe_name']}' wurde als '{r['name']}' gedeutet – bitte prüfen.")
    for r in all_bad:
        msg = f"⚠ NICHT BERECHNET: '{r['eingabe']}' – {r['fehler']}"
        if r.get("vorschlaege"):
            msg += " | Ähnlich: " + ", ".join(r["vorschlaege"])
        print(msg)
    if all_bad:
        print("→ Summe ist UNVOLLSTÄNDIG. Fehlende Posten mit anderem Namen (suche), über off_lookup.py oder als "
              "eigene Werte (@ pro 100 g / = pro Portion) ergänzen und neu rechnen.")
    if a.log is not None:
        print()
        print("PROTOKOLL-ZEILEN (an Protokoll-CSV anhängen):")
        print("datum;mahlzeit;lebensmittel;menge;kcal;eiweiss;fett;kh;ballaststoffe")
        for r in all_ok:
            print(";".join([a.datum or "", r["mahlzeit"] or a.log, r.get("anzeige", r["name"]), r["menge"]] +
                           [f"{r[k]:.1f}" for k in KEYS]))
    return 3 if all_bad else 0


# ----------------------------------------------------------------------------- suche / ranking / rest

def fmt_item(it, db):
    if it["typ"] == "gericht":
        return (f"[Gericht] {it['name']} – {it['portion']}: {it['kcal_min']:.0f}–{it['kcal_max']:.0f} kcal | "
                f"E {it['eiweiss']:g} g | F {it['fett']:g} g | KH {it['kh']:g} g")
    u = it["einheit"]
    por = db.portions.get(it["name"], {})
    ps = ", ".join(f"{k} {v:g} {u}" for k, v in por.items())
    syn = f" (auch: {', '.join(it['syn'][:6])})" if it["syn"] else ""
    return (f"{it['name']}{syn} – pro 100 {u}: {it['kcal']:g} kcal | E {it['eiweiss']:g} | F {it['fett']:g} | "
            f"KH {it['kh']:g} | Bst {it['ballaststoffe']:g}" + (f"\n    Portionen: {ps}" if ps else ""))


def cmd_suche(db, a):
    res = db.find(a.begriff, a.limit)
    if not res:
        print("Kein Treffer.")
        return 1
    for s, it in res:
        flag = "" if s >= 0.8 else "  (unsicher)" if s >= 0.62 else "  (schwach)"
        print(f"- {fmt_item(it, db)}{flag}")
    return 0


def cmd_ranking(db, a):
    items = [i for i in db.items if i["typ"] == "lm" and i["kcal"] > 5]
    if a.kategorie:
        items = [i for i in items if norm(a.kategorie) in norm(i["kategorie"])]
    keyf = {
        "eiweiss": lambda i: -i["eiweiss"],
        "eiweiss_pro_100kcal": lambda i: -(i["eiweiss"] / i["kcal"] * 100),
        "ballaststoffe": lambda i: -i["ballaststoffe"],
        "kcal_niedrig": lambda i: i["kcal"],
        "kcal": lambda i: -i["kcal"],
    }[a.nach]
    items = sorted(items, key=keyf)[: a.top]
    print("| # | Lebensmittel | kcal/100 | Eiweiß/100 | Eiweiß pro 100 kcal | Ballastst./100 |")
    print("|---:|---|---:|---:|---:|---:|")
    for n, i in enumerate(items, 1):
        print(f"| {n} | {i['name']} | {i['kcal']:g} | {i['eiweiss']:g} g | {i['eiweiss'] / i['kcal'] * 100:.1f} g | {i['ballaststoffe']:g} g |")
    return 0


PROTEINE = [("Hähnchenbrustfilet", 150), ("Putenbrust", 150), ("Lachs (Filet, roh)", 125), ("Kabeljau", 150),
            ("Rinderhack mager (5 %)", 125), ("Schweineschnitzel", 150), ("Garnelen", 150), ("Tofu natur", 175),
            ("Hühnerei (ganz, ohne Schale)", 165), ("Linsen, gekocht", 250), ("Kichererbsen, gekocht", 200),
            ("Rindersteak (Hüfte/Rumpsteak)", 180), ("Halloumi", 80)]
BEILAGEN = [("Kartoffeln, roh/gekocht", 200), ("Reis, gekocht (weiß)", 150), ("Nudeln, gekocht", 200),
            ("Süßkartoffel", 200), ("Spätzle, frisch/gekocht", 150), (None, 0)]
GEMUESE = [("Brokkoli", 200), ("Paprika, rot", 150), ("Zucchini", 200), ("Spinat", 200), ("Champignons", 150),
           ("Grüne Bohnen", 200), ("Blumenkohl", 200)]


def _nut(db, name, g):
    it = db.index[norm(name)][1]
    return {k: it[k] * g / 100 for k in KEYS}


def cmd_rest(db, a):
    budget, ziel_e = a.kcal, a.eiweiss or 0
    print(f"Restbudget: {budget:.0f} kcal" + (f", Eiweiß noch {ziel_e:.0f} g" if ziel_e else ""))
    # 1) Kombi-Mahlzeiten (warm): Eiweißquelle + Beilage + Gemüse + 1 EL Öl
    combos = []
    oil = _nut(db, "Pflanzenöl (Raps, Oliven, Sonnenblume)", 10)
    for pn, pg in PROTEINE:
        for bn, bg in BEILAGEN:
            for gn, gg in GEMUESE:
                for scale in (0.75, 1.0, 1.25):
                    tot = {k: oil[k] for k in KEYS}
                    r25 = lambda x: max(25, round(x / 25) * 25)
                    parts = [(pn, r25(pg * scale)), (gn, gg)] + ([(bn, r25(bg * scale))] if bn else [])
                    for n_, g_ in parts:
                        v = _nut(db, n_, g_)
                        for k in KEYS:
                            tot[k] += v[k]
                    if budget * 0.55 <= tot["kcal"] <= budget:
                        e_score = min(tot["eiweiss"], ziel_e) / ziel_e if ziel_e else tot["eiweiss"] / 60
                        score = 0.7 * e_score + 0.3 * (tot["kcal"] / budget)
                        combos.append((score, parts, tot))
    combos.sort(key=lambda x: -x[0])
    seen, shown, beil = set(), 0, defaultdict(int)
    print("\n**Warme Kombi-Gerichte (inkl. 1 EL Öl zum Braten):**\n")
    print("| Idee | kcal | Eiweiß |")
    print("|---|---:|---:|")
    for score, parts, tot in combos:
        key = parts[0][0]
        b = parts[2][0] if len(parts) > 2 else None
        if key in seen or beil[b] >= 2:
            continue
        seen.add(key)
        beil[b] += 1
        desc = " + ".join(f"{g:.0f} g {n.split(' (')[0].split(',')[0]}" for n, g in parts)
        print(f"| {desc} | {tot['kcal']:.0f} | {tot['eiweiss']:.0f} g |")
        shown += 1
        if shown >= a.top // 2:
            break
    # 2) Fertige Gerichte, die ins Budget passen
    dishes = [i for i in db.items if i["typ"] == "gericht" and i["kcal_max"] <= budget and i["kcal_min"] >= budget * 0.4]
    dishes.sort(key=lambda i: -i["eiweiss"] / i["kcal"])
    if dishes:
        print("\n**Gerichte (Restaurant/Imbiss/Kantine), die reinpassen:**\n")
        print("| Gericht | kcal | Eiweiß |")
        print("|---|---:|---:|")
        for i in dishes[:5]:
            print(f"| {i['name']} | {i['kcal_min']:.0f}–{i['kcal_max']:.0f} | {i['eiweiss']:g} g |")
    # 3) Eiweiß-Snacks
    snacks = []
    for i in db.items:
        if i["typ"] != "lm" or i["eiweiss"] < 8 or i["kategorie"].startswith(("Fleisch", "Fisch")):
            continue
        p = db.portions.get(i["name"], {})
        g = p.get("portion") or p.get("becher") or p.get("stück")
        if not g:
            continue
        kc, e = i["kcal"] * g / 100, i["eiweiss"] * g / 100
        if 60 <= kc <= budget and e >= 10:
            snacks.append((e / kc, i, g, kc, e))
    snacks.sort(key=lambda x: -x[0])
    print("\n**Schnelle Eiweiß-Snacks:**\n")
    print("| Snack | Portion | kcal | Eiweiß |")
    print("|---|---:|---:|---:|")
    for _, i, g, kc, e in snacks[:6]:
        print(f"| {i['name']} | {g:g} {i['einheit']} | {kc:.0f} | {e:.0f} g |")
    return 0


def cmd_bedarf(a):
    sport = a.sport
    if a.ziel == "abnehmen":
        lo, hi = (1.6, 2.2) if sport == "kraft" else (1.2, 1.6)
    elif a.ziel == "aufbauen":
        lo, hi = (1.6, 2.2)
    else:
        lo, hi = {"kraft": (1.4, 2.0), "ausdauer": (1.2, 1.6), "keiner": (0.8, 1.2)}[sport]
    if a.alter and a.groesse and a.geschlecht:
        s = 5 if a.geschlecht.lower().startswith("m") else -161
        grund = 10 * a.gewicht + 6.25 * a.groesse - 5 * a.alter + s
        gesamt = grund * a.pal
        ziel = gesamt * {"abnehmen": 0.8, "halten": 1.0, "aufbauen": 1.1}[a.ziel]
        minimum = 1500 if s == 5 else 1200
        print(f"Grundumsatz (Mifflin-St-Jeor): {grund:.0f} kcal")
        print(f"Gesamtumsatz (PAL {a.pal}): {gesamt:.0f} kcal  (Spanne bei PAL ±0,1: {grund * (a.pal - 0.1):.0f}–{grund * (a.pal + 0.1):.0f})")
        if ziel < minimum:
            print(f"⚠ Rechnerisches Ziel {ziel:.0f} kcal liegt unter {minimum} kcal – Ziel auf {minimum} kcal gesetzt; "
                  f"bei so niedrigem Bedarf ärztliche/ernährungstherapeutische Begleitung empfehlen.")
            ziel = minimum
        print(f"Zielzufuhr ({a.ziel}): {ziel:.0f} kcal/Tag (Defizit/Überschuss {ziel - gesamt:+.0f} kcal)")
        if a.ziel == "abnehmen":
            print(f"Erwartung: ca. {(gesamt - ziel) * 7 / 7000:.2f} kg/Woche (im Wochenmittel; Wasser schwankt)")
    else:
        ziel = None
        print("(Nur Eiweißbedarf – für kcal-Ziel Geschlecht, Alter und Größe angeben.)")
    e = (lo + hi) / 2 * a.gewicht
    print(f"Eiweiß: {lo * a.gewicht:.0f}–{hi * a.gewicht:.0f} g/Tag ({lo}–{hi} g/kg, Ziel '{a.ziel}', Sport '{sport}'; DGE-Minimum 0,8 g/kg)")
    print(f"Pro Mahlzeit: {0.3 * a.gewicht:.0f}–{0.4 * a.gewicht:.0f} g Eiweiß (0,3–0,4 g/kg), gut verteilt auf 3–5 Mahlzeiten")
    if ziel:
        f = ziel * 0.30 / 9
        kh = max(0, (ziel - 4 * e - 9 * f) / 4)
        print(f"Vorschlag Makros: Eiweiß {e:.0f} g · Fett {f:.0f} g (30 %) · KH {kh:.0f} g · Ballaststoffe ≥ 30 g")
    return 0


def cmd_tag(a):
    rows = list(csv.DictReader(open(a.datei, encoding="utf-8"), delimiter=";"))
    days = defaultdict(lambda: defaultdict(float))
    meals = defaultdict(lambda: defaultdict(float))
    for r in rows:
        d = r.get("datum") or "ohne Datum"
        for k in KEYS:
            days[d][k] += num(r.get(k, 0))
            meals[(d, r.get("mahlzeit", ""))][k] += num(r.get(k, 0))
    print("| Datum | kcal | Eiweiß | Fett | KH | Ballastst. |" + (" Ziel-Δ kcal |" if a.ziel_kcal else ""))
    print("|---|---:|---:|---:|---:|---:|" + ("---:|" if a.ziel_kcal else ""))
    for d in sorted(days):
        t = days[d]
        line = f"| {d} | {t['kcal']:.0f} | {t['eiweiss']:.0f} g | {t['fett']:.0f} g | {t['kh']:.0f} g | {t['ballaststoffe']:.0f} g |"
        if a.ziel_kcal:
            line += f" {t['kcal'] - a.ziel_kcal:+.0f} |"
        print(line)
    if len(days) > 1:
        avg = {k: sum(days[d][k] for d in days) / len(days) for k in KEYS}
        print(f"\nDurchschnitt über {len(days)} Tage: {avg['kcal']:.0f} kcal · Eiweiß {avg['eiweiss']:.0f} g · "
              f"Fett {avg['fett']:.0f} g · KH {avg['kh']:.0f} g · Ballaststoffe {avg['ballaststoffe']:.0f} g")
    if a.ziel_eiweiss:
        hit = sum(1 for d in days if days[d]["eiweiss"] >= a.ziel_eiweiss)
        print(f"Eiweißziel ({a.ziel_eiweiss:.0f} g) erreicht an {hit} von {len(days)} Tagen")
    print("\nNach Mahlzeit:")
    for (d, m), t in sorted(meals.items()):
        print(f"  {d} {m or '–'}: {t['kcal']:.0f} kcal, {t['eiweiss']:.0f} g Eiweiß")
    return 0


# ----------------------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("mahlzeit")
    m.add_argument("posten", nargs="+")
    m.add_argument("--ke", action="store_true", help="Kohlenhydrateinheiten (KE/BE) zeigen")
    m.add_argument("--bs", action="store_true", help="Ballaststoffe-Spalte zeigen")
    m.add_argument("--ziel-kcal", type=float)
    m.add_argument("--ziel-eiweiss", type=float)
    m.add_argument("--bisher-kcal", type=float)
    m.add_argument("--bisher-eiweiss", type=float)
    m.add_argument("--json", action="store_true")
    m.add_argument("--log", metavar="MAHLZEIT", nargs="?", const="", help="zusätzlich Protokoll-CSV-Zeilen ausgeben")
    m.add_argument("--datum")
    s = sub.add_parser("suche")
    s.add_argument("begriff")
    s.add_argument("--limit", type=int, default=6)
    r = sub.add_parser("ranking")
    r.add_argument("--nach", default="eiweiss_pro_100kcal",
                   choices=["eiweiss", "eiweiss_pro_100kcal", "ballaststoffe", "kcal_niedrig", "kcal"])
    r.add_argument("--kategorie")
    r.add_argument("--top", type=int, default=15)
    rs = sub.add_parser("rest")
    rs.add_argument("--kcal", type=float, required=True)
    rs.add_argument("--eiweiss", type=float)
    rs.add_argument("--top", type=int, default=12)
    b = sub.add_parser("bedarf")
    b.add_argument("--geschlecht")
    b.add_argument("--alter", type=float)
    b.add_argument("--gewicht", type=float, required=True)
    b.add_argument("--groesse", type=float)
    b.add_argument("--sport", choices=["kraft", "ausdauer", "keiner"], default="keiner")
    b.add_argument("--pal", type=float, default=1.4)
    b.add_argument("--ziel", choices=["abnehmen", "halten", "aufbauen"], default="halten")
    t = sub.add_parser("tag")
    t.add_argument("datei")
    t.add_argument("--ziel-kcal", type=float)
    t.add_argument("--ziel-eiweiss", type=float)
    a = ap.parse_args()

    if a.cmd == "bedarf":
        sys.exit(cmd_bedarf(a))

    if a.cmd == "tag":
        sys.exit(cmd_tag(a))
    db = DB()
    sys.exit({"mahlzeit": cmd_mahlzeit, "suche": cmd_suche, "ranking": cmd_ranking, "rest": cmd_rest}[a.cmd](db, a))


if __name__ == "__main__":
    main()
