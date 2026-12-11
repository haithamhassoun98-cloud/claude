#!/usr/bin/env python3
"""Nährwertrechner auf Basis des Bundeslebensmittelschlüssels (BLS 4.0, Max Rubner-Institut).

Werte pro 100 g für ~7.100 Lebensmittel (roh, gegart, verarbeitet) plus eigene Produkte
(Etikett/Barcode) aus meine_produkte.csv. Nur Python-Standardbibliothek.

Befehle:
  suche   "Brokkoli"                 Treffer mit BLS-Code und Werten pro 100 g
  info    G312100                    alle Kernwerte eines BLS-Eintrags
  mahlzeit "Brokkoli:200g" "G312100:150g" "Apfel:1" "Skyr Marke:150g@63/11/0.2/4"
                                     Summe einer Mahlzeit (Gramm, Stück, Scheibe, EL …)
  ranking --gruppe gemuese --nach eiweiss
  bedarf  --geschlecht w --alter 30 --gewicht 65 --groesse 168 --pal 1.5 --ziel halten
  tag     protokoll.csv              Auswertung eines Protokolls (aus --log Zeilen)

Datenquelle: Max Rubner-Institut (2025): Bundeslebensmittelschlüssel (BLS), Version 4.0 –
Deutsche Nährstoffdatenbank. Karlsruhe. DOI: 10.25826/Data20251217-134202-0. Lizenz CC BY 4.0.
"""
import argparse
import csv
import json
import os
import re
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "..", "data")
QUELLE_BLS = "BLS 4.0 (MRI)"

KEYS = ["kcal", "eiweiss", "fett", "kh", "zucker", "ballaststoffe", "gesfett", "salz"]
PREP_WORDS = {"roh", "gekocht", "gegart", "gebraten", "gedünstet", "gedämpft", "gegrillt", "geschmort",
              "gebacken", "frittiert", "konserve", "getrocknet", "tiefgefroren", "geröstet", "püree",
              "blanchiert", "mariniert", "geräuchert", "pulver", "saft", "abgetropft", "zubereitet"}
PENALTY_WORDS = {"konserve", "tiefgefroren", "getrocknet", "pulver", "instantpulver", "gesüßt",
                 "glutenfrei", "laktosefrei", "angereichert", "trockenprodukt", "mariniert", "eiweißarm",
                 "natriumarm", "süßungsmitteln", "beikost", "kindernahrung", "gezuckert", "aromatisiert",
                 "mehl", "grieß", "grütze", "stärke", "kleie", "saft", "nektar", "sirup", "öl", "mus"}
GRUPPEN = {
    "brot": "B", "getreide": "C", "backwaren": "D", "eier_nudeln": "E", "obst": "F", "gemuese": "G",
    "huelsenfruechte_nuesse": "H", "kartoffeln_pilze": "K", "milch_kaese": "M", "getraenke": "N",
    "alkohol": "P", "fette_oele": "Q", "wuerzmittel": "R", "suesswaren": "S", "fisch": "T",
    "fleisch": "U", "gefluegel_innereien": "V", "wurst": "W", "gerichte": "XY",
}


# ----------------------------------------------------------------------------- Hilfen

def norm(s):
    s = s.lower()
    s = re.sub(r"[();:\"'!?]", " ", s)
    s = re.sub(r"(?<!\d)[.,]|[.,](?!\d)", " ", s)   # Satzzeichen weg, Dezimalzahlen (3,5) bleiben
    s = s.replace("/", " ").replace("-", " ")
    return " ".join(s.split())


def toks(s):
    return norm(s).split()


def num(v, default=0.0):
    if v is None or v == "":
        return default
    try:
        return float(str(v).replace(",", "."))
    except ValueError:
        return default


def singular_variants(t):
    out = {t}
    for suf in ("en", "n", "e", "s"):
        if t.endswith(suf) and len(t) - len(suf) >= 3:
            out.add(t[: -len(suf)])
    return out


def f1(v):
    return f"{v:.1f}".replace(".", ",")


# ----------------------------------------------------------------------------- Datenbank

class DB:
    def __init__(self, produkte_pfad=None):
        self.rows = []
        with open(os.path.join(DATA, "bls.csv"), encoding="utf-8") as f:
            for r in csv.DictReader(f, delimiter=";"):
                it = {"code": r["code"], "name": r["name"], "name_en": r["name_en"], "quelle": QUELLE_BLS}
                for k in ["kj", "kcal", "eiweiss", "fett", "kh", "zucker", "ballaststoffe", "gesfett", "salz",
                          "alkohol", "wasser"]:
                    it[k] = None if r[k] == "" else float(r[k])
                it["_t"] = toks(r["name"])
                it["_te"] = toks(r["name_en"])
                self.rows.append(it)
        self.by_code = {r["code"]: r for r in self.rows}
        self.syn = {}
        with open(os.path.join(DATA, "synonyme.csv"), encoding="utf-8") as f:
            for r in csv.DictReader(f, delimiter=";"):
                v = r["bls_suchbegriff"].strip()
                self.syn[norm(r["alltagswort"])] = v if v.startswith("?") else norm(v)
        self.portions = []
        with open(os.path.join(DATA, "portionen.csv"), encoding="utf-8") as f:
            for r in csv.DictReader(f, delimiter=";"):
                self.portions.append((r["bls_name_beginnt_mit"], r["einheit"].lower(), float(r["gramm"]),
                                      r.get("hinweis") or ""))
        self.produkte = []
        self.produkte_pfad = produkte_pfad or os.environ.get("NAEHRWERT_PRODUKTE") or "meine_produkte.csv"
        if os.path.exists(self.produkte_pfad):
            with open(self.produkte_pfad, encoding="utf-8") as f:
                for r in csv.DictReader(f, delimiter=";"):
                    it = {"code": "", "ean": r.get("ean") or "",
                          "name": r["name"] + (f" ({r['marke']})" if r.get("marke") else ""),
                          "marke": r.get("marke") or "", "quelle": r.get("quelle") or "Etikett",
                          "portion_g": num(r.get("portion_g"), None)}
                    for k in KEYS:
                        it[k] = None if (r.get(k) or "") == "" else num(r[k])
                    it["_t"] = toks(r["name"] + " " + it["marke"])
                    self.produkte.append(it)

    # --- Suche
    def expand(self, query):
        q = norm(query)
        if q in self.syn:
            return self.syn[q]
        t = q.split()
        out, i = [], 0
        while i < len(t):
            for n in (3, 2, 1):   # längste bekannte Wortfolge zuerst
                ph = " ".join(t[i:i + n])
                if i + n <= len(t) and ph in self.syn and not self.syn[ph].startswith("?"):
                    out.append(self.syn[ph]); i += n
                    break
            else:
                out.append(t[i]); i += 1
        return " ".join(out)

    @staticmethod
    def _tok_score(qt, names):
        best = 0.0
        joined = [a + b for a, b in zip(names, names[1:])]   # "chia samen" ↔ "chiasamen"
        for v in singular_variants(qt):
            for nt in names + joined:
                if nt == v:
                    s = 3.0
                elif len(v) >= 4 and nt.startswith(v):
                    s = 1.6   # Kompositum: "joghurt" → "joghurteis"
                elif len(v) >= 4 and v in nt:
                    s = 1.0   # "zwiebel" → "speisezwiebel"
                else:
                    continue
                best = max(best, s if v == qt else s - 0.2)
        return best

    def score(self, it, qt, en=False):
        names = it["_te"] if en else it["_t"]
        total = 0.0
        for t in qt:
            s = self._tok_score(t, names)
            if s == 0:
                return None
            total += s
        first = self._tok_score(qt[0], names[:1]) if names else 0
        total += 2.0 if first >= 2.8 else (1.0 if first > 0 else 0)
        has_prep = any(t in PREP_WORDS for t in qt)
        if not has_prep and ("roh" in names or "raw" in names):
            total += 1.5
        if it["code"][:1] in ("X", "Y"):
            total -= 3.0
        for w in PENALTY_WORDS:
            if w in names and w not in qt:
                total -= 1.0
        unmatched = sum(1 for n in names if n not in ("roh", "raw") and len(n) >= 3 and n.isalpha()
                        and self._tok_score(n, qt) == 0)
        total -= 0.25 * unmatched
        return total

    def search(self, query, limit=8, gruppe=None):
        out = []
        q = query.strip()
        if re.fullmatch(r"[A-Z][0-9A-Z]{6}", q) and q in self.by_code:
            return [(99, self.by_code[q])]
        qn = toks(q)
        for p in self.produkte:
            if q and (q == p["ean"] or (qn and all(self._tok_score(t, p["_t"]) > 0 for t in qn))):
                out.append((50, p))
        exp = self.expand(q)
        if exp.startswith("?"):   # Sammelbegriff: in der Suche wörtlich suchen
            exp = q
        qt = toks(exp)
        for variant in ([qt, qn] if qt != qn else [qt]):   # erst mit Synonymen, dann wörtlich
            for it in self.rows:
                if gruppe and it["code"][:1] not in gruppe:
                    continue
                s = self.score(it, variant)
                if s is not None:
                    out.append((s, it))
            if out:
                break
            if not out and qn:   # Fallback: englische Bezeichnung ("chicken breast")
                for it in self.rows:
                    if gruppe and it["code"][:1] not in gruppe:
                        continue
                    s = self.score(it, qn, en=True)
                    if s is not None:
                        out.append((s, it))
        out.sort(key=lambda x: (-x[0], len(x[1]["name"])))
        return out[:limit]

    def portion(self, it, unit):
        best = None
        for pref, u, g, hint in self.portions:
            if u != unit:
                continue
            if pref == "*":
                if best is None:
                    best = (0, g, hint or "allgemeines Maß")
            elif it["name"].startswith(pref) and (best is None or len(pref) > best[0]):
                best = (len(pref), g, hint)
        return None if best is None else (best[1], best[2], best[0] > 0)

    def portion_units(self, it):
        return sorted({(u, g) for pref, u, g, _ in self.portions if pref != "*" and it["name"].startswith(pref)},
                      key=lambda x: x[1])


# ----------------------------------------------------------------------------- Mengen

UNIT_ALIASES = {
    "g": "g", "gr": "g", "gramm": "g", "kg": "kg", "ml": "ml", "l": "l", "liter": "l", "cl": "cl", "dl": "dl",
    "el": "el", "esslöffel": "el", "tl": "tl", "teelöffel": "tl", "stück": "stück", "stk": "stück",
    "st": "stück", "x": "stück", "scheibe": "scheibe", "scheiben": "scheibe", "klein": "klein",
    "kleine": "klein", "kleiner": "klein", "groß": "groß", "große": "groß", "großer": "groß", "gross": "groß",
    "mittel": "stück", "mittelgroß": "stück", "handvoll": "handvoll", "tasse": "tasse",
    "tassen": "tasse", "glas": "glas", "becher": "becher", "zehe": "zehe", "zehen": "zehe",
    "portion": "portion", "packung": "packung", "dose": "dose", "dosen": "dose",
}
MASS = {"g": 1, "kg": 1000, "ml": 1, "l": 1000, "cl": 10, "dl": 100}
WORDS = {"ein": 1, "eine": 1, "einen": 1, "einer": 1, "halb": 0.5, "halbe": 0.5, "zwei": 2, "drei": 3,
         "vier": 4, "fünf": 5, "½": 0.5, "¼": 0.25, "¾": 0.75}


def parse_amount(s):
    """'150g' → (150,'g'); '2 Scheiben' → (2,'scheibe'); '1,5 l' → (1.5,'l'); '' → (None,None)."""
    s = (s or "").strip().lower().replace(",", ".")
    if not s:
        return None, None
    parts = s.split()
    if parts[0] in WORDS:
        n = WORDS[parts[0]]
        u = UNIT_ALIASES.get(parts[1], parts[1]) if len(parts) > 1 else "stück"
        return n, u
    m = re.match(r"^(\d+(?:\.\d+)?|\d+/\d+|[½¼¾])\s*([a-zäöüß]*)\.?$", s)
    if not m:
        raise ValueError(f"Menge nicht verstanden: '{s}'")
    n, u = m.group(1), m.group(2)
    if n in WORDS:
        n = WORDS[n]
    elif "/" in n:
        a, b = n.split("/")
        n = float(a) / float(b)
    else:
        n = float(n)
    if not u:
        u = "g" if n >= 10 else "stück"
    if u not in UNIT_ALIASES:
        raise ValueError(f"Einheit nicht verstanden: '{u}'")
    return n, UNIT_ALIASES[u]


def grams(db, it, n, unit):
    """→ (gramm, hinweis, geschätzt?)"""
    if unit in MASS:
        g = n * MASS[unit]
        hint = ""
        if unit in ("ml", "l", "cl", "dl") and it.get("code", "")[:1] == "Q":
            g *= 0.92
            hint = "Öl: 1 ml ≈ 0,92 g"
        return g, hint, False
    if it.get("portion_g") and unit in ("stück", "portion", "packung"):
        return n * it["portion_g"], "Portion laut Etikett", False
    p = db.portion(it, unit)
    if p is None:
        raise ValueError(f"Kein Stückgewicht für „{it['name']}“ in Einheit '{unit}' hinterlegt – bitte in Gramm angeben")
    g, hint, specific = p
    return n * g, hint, True


# ----------------------------------------------------------------------------- Posten

def parse_posten(s):
    custom = None
    if "@" in s:
        s, c = s.split("@", 1)
        quelle = None
        if "#" in c:
            c, quelle = c.split("#", 1)
        vals = [num(x, None) for x in c.split("/")]
        if len(vals) < 4 or any(v is None for v in vals[:4]):
            raise ValueError(f"@-Werte erwartet als kcal/Eiweiß/Fett/KH[/Ballaststoffe][#Quelle] pro 100 g: '{c}'")
        custom = dict(zip(["kcal", "eiweiss", "fett", "kh", "ballaststoffe"], vals))
        custom["_quelle"] = (quelle or "").strip() or None
    if ":" in s:
        name, menge = s.rsplit(":", 1)
    else:
        m = re.match(r"^\s*(\d+(?:[.,]\d+)?\s*(?:g|kg|ml|l)?)\s+(.+)$", s, re.I)
        name, menge = (m.group(2), m.group(1)) if m else (s, "")
    return name.strip(), menge.strip(), custom


def resolve(db, name, custom):
    if custom:
        it = {"code": "", "name": name, "quelle": custom.get("_quelle") or "Etikett/eigene Werte", "portion_g": None}
        it.update({k: custom.get(k) for k in KEYS})
        return it, []
    exp = db.expand(name)
    if exp.startswith("?"):
        raise ValueError(f"„{name}“ ist zu allgemein – {exp[1:].strip()}")
    hits = db.search(name, limit=5)
    if not hits:
        return None, []
    best_s, best = hits[0]
    if best_s == 99 or best_s == 50:   # exakter BLS-Code bzw. eigenes Produkt
        return best, []
    if best.get("code") and not any(db._tok_score(t, best["_t"] + [a + b for a, b in zip(best["_t"], best["_t"][1:])]) >= 2.8
                                     for t in toks(db.expand(name)) + toks(name)):
        raise ValueError(f"„{name}“ ist zu allgemein/unklar (bester Treffer wäre „{best['name']}“) – "
                         f"bitte genauer benennen (Sorte, Zubereitung) oder mit `suche` den Code wählen")
    # Alternativen nur zeigen, wenn sie ähnlich gut passen UND andere Werte haben (sonst nur Rauschen)
    teile = ("eigelb", "eiklar", "pulver")
    alt = [it for sc, it in hits[1:] if best_s - sc < 0.6 and not any(t in it["_t"] and t not in toks(name) for t in teile) and best.get("kcal") and it.get("kcal") is not None
           and abs(it["kcal"] - best["kcal"]) / max(best["kcal"], 1) > 0.10]
    return best, alt[:3]


def calc(db, posten_list):
    rows, problems = [], []
    group = ""
    for p in posten_list:
        if p.startswith("#"):
            group = p[1:].strip()
            continue
        try:
            name, menge, custom = parse_posten(p)
            it, alt = resolve(db, name, custom)
            if it is None and re.fullmatch(r"\d{8,14}", name):
                problems.append(f"⚠ EAN {name} nicht in meine_produkte.csv – zuerst `barcode.py {name} --speichern` ausführen")
                continue
            if it is None:
                problems.append(f"⚠ NICHT GEFUNDEN: '{name}' – mit `suche` einen BLS-Eintrag wählen, "
                                f"Barcode/Etikett nutzen oder als \"{name}:MENGE@kcal/E/F/KH\" angeben")
                continue
            n, unit = parse_amount(menge)
            if n is None:
                if it.get("portion_g") or (db.portion(it, "stück") or (0, 0, False))[2]:
                    n, unit = 1, "stück"
                else:
                    problems.append(f"⚠ MENGE FEHLT: '{name}' (→ {it['name']}) – bitte Gramm angeben")
                    continue
            g, hint, est = grams(db, it, n, unit)
        except ValueError as e:
            problems.append(f"⚠ {e}")
            continue
        row = {"gruppe": group, "eingabe": name, "name": it["name"], "code": it.get("code", ""),
               "quelle": it["quelle"], "gramm": g, "menge": menge or f"1 {unit}", "hinweis": hint, "einheit": unit,
               "geschaetzt": est, "fehlend": [], "na": [],
               "alternativen": [f"{a['name']} [{a['code'] or 'eigenes Produkt'}]" for a in alt]}
        for k in KEYS:
            v = it.get(k)
            if v is None:
                row["na"].append(k)
                if k in ("kcal", "eiweiss", "fett", "kh"):
                    row["fehlend"].append(k)
                v = 0.0
            row[k] = v * g / 100
        rows.append(row)
    return rows, problems


def print_table(rows, a):
    cols = ["kcal", "eiweiss", "fett", "kh"] + (["zucker"] if a.zucker else []) \
        + (["ballaststoffe"] if a.bs else []) + (["salz"] if a.salz else [])
    head = {"kcal": "kcal", "eiweiss": "Eiweiß", "fett": "Fett", "kh": "KH", "zucker": "Zucker",
            "ballaststoffe": "Ballastst.", "salz": "Salz"}

    def cells(d):
        na = d.get("na", [])
        return [("–" if c in na else f"{d[c]:.0f}" if c == "kcal" else f1(d[c])) for c in cols] + ([f1(d["kh"] / a.ke_g)] if a.ke else [])

    print("| Lebensmittel [Quelle] | Menge | " + " | ".join(head[c] for c in cols) + (" | KE" if a.ke else "") + " |")
    print("|---|---:|" + "---:|" * (len(cols) + (1 if a.ke else 0)))
    groups = []
    for r in rows:
        if not groups or groups[-1][0] != r["gruppe"]:
            groups.append((r["gruppe"], []))
        groups[-1][1].append(r)
    tot = defaultdict(float)
    blank = " | ".join("" for _ in range(len(cols) + (1 if a.ke else 0)))
    for gname, grs in groups:
        sub = defaultdict(float)
        if gname:
            print(f"| **{gname}** | | {blank} |")
        for r in grs:
            label = r["name"] + (f" [{r['code']}]" if r["code"] else f" [{r['quelle']}]")
            gtxt = f"{r['gramm']:.0f} g"
            if r["einheit"] in ("ml", "l", "cl", "dl"):
                gtxt = f"{r['menge']}" + (f" (~{gtxt})" if r["hinweis"] else "")
            elif r["geschaetzt"]:
                gtxt = f"{r['menge']} (~{gtxt})"
            print(f"| {label} | {gtxt} | " + " | ".join(cells(r)) + " |")
            for k in KEYS:
                sub[k] += r[k]
                tot[k] += r[k]
        if gname and len(groups) > 1:
            print(f"| *Summe {gname}* | | " + " | ".join(cells(sub)) + " |")
    print(f"| **Gesamt** | **{sum(r['gramm'] for r in rows):.0f} g** | "
          + " | ".join(f"**{c}**" for c in cells(tot)) + " |")
    return tot


def cmd_mahlzeit(db, a):
    rows, problems = calc(db, a.posten)
    if a.json:
        print(json.dumps({"posten": rows, "probleme": problems}, ensure_ascii=False, indent=1))
        return 0 if rows else 1
    if problems:
        print("⚠⚠ UNVOLLSTÄNDIG – diese Posten sind NICHT in der Summe enthalten:\n" + "\n".join(problems) + "\n")
    if rows:
        tot = print_table(rows, a)
        if problems:
            print(f"**Summe unvollständig: {len(problems)} Posten fehlen (siehe oben) – erst klären, dann neu rechnen.**")
        k = tot["kcal"] or 1
        rest = 100 - (4 * tot['eiweiss'] + 9 * tot['fett'] + 4 * tot['kh']) / k * 100
        print(f"\nEnergieverteilung: Eiweiß {4 * tot['eiweiss'] / k * 100:.0f} % · Fett {9 * tot['fett'] / k * 100:.0f} % · "
              f"KH {4 * tot['kh'] / k * 100:.0f} %" + (f" · Rest {rest:.0f} % (Ballaststoffe, Alkohol, org. Säuren)" if rest >= 3 else ""))
        if a.ke:
            print(f"KE: 1 KE = {a.ke_g:g} g verwertbare Kohlenhydrate (Ballaststoffe nicht eingerechnet)")
        notes = []
        for r in rows:
            if r["geschaetzt"]:
                notes.append(f"~ {r['eingabe']}: Gewicht geschätzt ({r['menge']} ≈ {r['gramm']:.0f} g"
                             + (f"; {r['hinweis']}" if r["hinweis"] else "") + ") – abgewogen wird es exakt")
            elif r["hinweis"]:
                notes.append(f"• {r['eingabe']}: {r['hinweis']}")
            shown = [k for k in r["na"] if k in ("kcal", "eiweiss", "fett", "kh") or getattr(a, {"ballaststoffe": "bs"}.get(k, k), False)]
            if shown:
                notes.append(f"• {r['name']}: keine Angabe für {', '.join(shown)} („–“, in der Summe nicht enthalten)")
            if r["code"] and r["alternativen"]:
                notes.append(f"? „{r['eingabe']}“ → {r['name']} gewählt; ähnlich passend, aber andere Werte: "
                             f"{'; '.join(r['alternativen'])} – bei Bedarf Code direkt angeben")
        if notes:
            print("\n" + "\n".join(notes))
        if a.ziel_kcal:
            t = (a.bisher_kcal or 0) + tot["kcal"]
            print(f"\nTag bisher inkl. dieser Mahlzeit: {t:.0f} kcal → Rest bis {a.ziel_kcal:.0f}: {a.ziel_kcal - t:+.0f} kcal")
        if a.ziel_eiweiss:
            e = (a.bisher_eiweiss or 0) + tot["eiweiss"]
            print(f"Eiweiß bisher: {e:.0f} g → Rest bis {a.ziel_eiweiss:.0f} g: {a.ziel_eiweiss - e:+.0f} g")
        quellen = sorted({r["quelle"] for r in rows})
        q = ["Max Rubner-Institut, Bundeslebensmittelschlüssel 4.0 (CC BY 4.0)" if x == QUELLE_BLS else x for x in quellen]
        print("Quellen: " + "; ".join(q))
    if a.log is not None and rows:
        print("\nProtokollzeilen:\ndatum;mahlzeit;lebensmittel;code;gramm;" + ";".join(KEYS))
        for r in rows:
            print(";".join([a.datum or "", a.log or r["gruppe"], r["name"], r["code"], f"{r['gramm']:.0f}"]
                           + [f"{r[k]:.1f}" for k in KEYS]))
    return 1 if problems else 0


def fmt_vals(it):
    def v(k):
        x = it.get(k)
        return "–" if x is None else (f"{x:.0f}" if k == "kcal" else f1(x) + " g")
    return (f"{v('kcal')} kcal · Eiweiß {v('eiweiss')} · Fett {v('fett')} · KH {v('kh')} (Zucker {v('zucker')}) · "
            f"Ballastst. {v('ballaststoffe')} · Salz {v('salz')}")


def cmd_suche(db, a):
    gr = GRUPPEN.get(a.gruppe) if a.gruppe else None
    hits = db.search(a.begriff, limit=a.limit, gruppe=gr)
    if not hits:
        print(f"Kein Treffer für '{a.begriff}' (gesucht als '{db.expand(a.begriff)}'). Tipp: Grundwort verwenden "
              f"(z. B. 'Broccoli', 'Hähnchen Brustfilet', 'Teigwaren') – verpackte Produkte per Barcode/Open Food Facts.")
        return 1
    exp = db.expand(a.begriff)
    if exp.startswith("?"):
        print(f"Hinweis: „{a.begriff}“ ist ein Sammelbegriff – {exp[1:].strip()}. Wörtliche Treffer:")
    elif norm(exp) != norm(a.begriff):
        print(f"(gesucht als '{exp}')")
    print("Werte pro 100 g (essbarer Anteil):\n")
    for i, (s, it) in enumerate(hits):
        st = db.portion_units(it)
        extra = ("\n    Stückgewicht: " + ", ".join(f"{u} ≈ {g:g} g" for u, g in st)) if st else ""
        if it.get("portion_g"):
            extra += f"\n    Portion laut Etikett: {it['portion_g']:g} g"
        code = it["code"] or ("eigenes Produkt" + (f", EAN {it['ean']}" if it.get("ean") else ""))
        print(f"{'→' if i == 0 else ' '} [{code}] {it['name']}" + (f" ({it['marke']})" if it.get("marke") else "")
              + f"\n    {fmt_vals(it)}{extra}")
    first = hits[0][1]
    print(f"\n→ = bester Treffer. Exakt rechnen mit dem Code: \"{first['code'] or first['name']}:150g\". "
          f"Zubereitung beachten (roh / gekocht / gebraten haben eigene Einträge).")
    return 0


def cmd_info(db, a):
    it = db.by_code.get(a.code)
    if not it:
        print(f"Code {a.code} nicht gefunden")
        return 1
    print(f"[{it['code']}] {it['name']}  ({it['name_en']})\nPro 100 g:")
    lab = [("kj", "Energie", "kJ"), ("kcal", "Energie", "kcal"), ("fett", "Fett", "g"),
           ("gesfett", "  davon gesättigte Fettsäuren", "g"), ("kh", "Kohlenhydrate (verfügbar)", "g"),
           ("zucker", "  davon Zucker", "g"), ("ballaststoffe", "Ballaststoffe", "g"), ("eiweiss", "Eiweiß", "g"),
           ("salz", "Salz", "g"), ("alkohol", "Alkohol", "g"), ("wasser", "Wasser", "g")]
    for k, n, u in lab:
        x = it.get(k)
        print(f"  {n:32s} {'–' if x is None else (f'{x:.0f}' if u in ('kJ', 'kcal') else f1(x))} {u}")
    st = db.portion_units(it)
    if st:
        print("Stückgewicht: " + ", ".join(f"{u} ≈ {g:g} g" for u, g in st))
    print("Quelle: Max Rubner-Institut, BLS 4.0 (CC BY 4.0)")
    return 0


def cmd_ranking(db, a):
    gr = GRUPPEN[a.gruppe] if a.gruppe else None
    items = [it for it in db.rows if (not gr or it["code"][:1] in gr) and (a.gruppe == "gerichte" or it["code"][:1] not in "XY")
             and it["kcal"] and (not a.roh or "roh" in it["_t"])]
    key = {"eiweiss": lambda i: i["eiweiss"] or 0, "ballaststoffe": lambda i: i["ballaststoffe"] or 0,
           "kcal_niedrig": lambda i: -(i["kcal"] or 0), "kcal": lambda i: i["kcal"] or 0,
           "eiweiss_pro_100kcal": lambda i: (i["eiweiss"] or 0) / i["kcal"] * 100,
           "zucker_niedrig": lambda i: -(i["zucker"] or 0)}[a.nach]
    items.sort(key=key, reverse=True)
    print("| # | Lebensmittel [BLS-Code] | kcal | Eiweiß | Fett | KH | Ballastst. | Eiweiß/100 kcal |")
    print("|---:|---|---:|---:|---:|---:|---:|---:|")
    for i, it in enumerate(items[:a.top], 1):
        print(f"| {i} | {it['name']} [{it['code']}] | {it['kcal']:.0f} | {f1(it['eiweiss'] or 0)} | {f1(it['fett'] or 0)} | "
              f"{f1(it['kh'] or 0)} | {f1(it['ballaststoffe'] or 0)} | {f1((it['eiweiss'] or 0) / it['kcal'] * 100)} |")
    print("Werte pro 100 g. Quelle: MRI, BLS 4.0")
    return 0


def cmd_bedarf(a):
    sport = a.sport
    if a.ziel == "abnehmen":
        lo, hi = (1.6, 2.2) if sport == "kraft" else (1.2, 1.6)
    elif a.ziel == "aufbauen":
        lo, hi = (1.6, 2.2)
    else:
        lo, hi = {"kraft": (1.4, 2.0), "ausdauer": (1.2, 1.6), "keiner": (0.8, 1.2)}[sport]
    ziel = None
    if a.alter and a.groesse and a.geschlecht:
        s = 5 if a.geschlecht.lower().startswith("m") else -161
        grund = 10 * a.gewicht + 6.25 * a.groesse - 5 * a.alter + s
        gesamt = grund * a.pal
        ziel = gesamt * {"abnehmen": 0.8, "halten": 1.0, "aufbauen": 1.1}[a.ziel]
        minimum = 1500 if s == 5 else 1200
        print(f"Grundumsatz (Mifflin-St-Jeor): {grund:.0f} kcal")
        print(f"Gesamtumsatz (PAL {a.pal}): {gesamt:.0f} kcal  (bei PAL ±0,1: {grund * (a.pal - 0.1):.0f}–{grund * (a.pal + 0.1):.0f})")
        if ziel < minimum:
            print(f"⚠ Rechnerisches Ziel {ziel:.0f} kcal liegt unter {minimum} kcal – auf {minimum} kcal gesetzt; "
                  f"bei so niedrigem Bedarf fachliche Begleitung empfehlen.")
            ziel = minimum
        print(f"Zielzufuhr ({a.ziel}): {ziel:.0f} kcal/Tag ({ziel - gesamt:+.0f} kcal)")
        if a.ziel == "abnehmen":
            print(f"Erwartung: ca. {(gesamt - ziel) * 7 / 7000:.2f} kg/Woche im Wochenmittel")
    else:
        print("(Nur Eiweißbedarf – für ein kcal-Ziel Geschlecht, Alter und Größe angeben.)")
    e = (lo + hi) / 2 * a.gewicht
    print(f"Eiweiß: {lo * a.gewicht:.0f}–{hi * a.gewicht:.0f} g/Tag ({lo}–{hi} g/kg; DGE-Minimum 0,8 g/kg)")
    if ziel:
        f = ziel * 0.30 / 9
        kh = max(0, (ziel - 4 * e - 9 * f) / 4)
        print(f"Vorschlag Makros: Eiweiß {e:.0f} g · Fett {f:.0f} g (30 %) · KH {kh:.0f} g · Ballaststoffe ≥ 30 g")
    return 0


def cmd_tag(a):
    with open(a.datei, encoding="utf-8") as f:
        rows = list(csv.DictReader(f, delimiter=";"))
    days = defaultdict(lambda: defaultdict(float))
    for r in rows:
        d = r.get("datum") or "ohne Datum"
        for k in KEYS:
            days[d][k] += num(r.get(k))
    print("| Datum | kcal | Eiweiß | Fett | KH | Ballastst. |" + (" Δ Ziel |" if a.ziel_kcal else ""))
    print("|---|---:|---:|---:|---:|---:|" + ("---:|" if a.ziel_kcal else ""))
    for d in sorted(days):
        t = days[d]
        print(f"| {d} | {t['kcal']:.0f} | {t['eiweiss']:.0f} g | {t['fett']:.0f} g | {t['kh']:.0f} g | "
              f"{t['ballaststoffe']:.0f} g |" + (f" {t['kcal'] - a.ziel_kcal:+.0f} |" if a.ziel_kcal else ""))
    if len(days) > 1:
        avg = {k: sum(days[d][k] for d in days) / len(days) for k in KEYS}
        print(f"\nDurchschnitt ({len(days)} Tage): {avg['kcal']:.0f} kcal · Eiweiß {avg['eiweiss']:.0f} g · "
              f"Fett {avg['fett']:.0f} g · KH {avg['kh']:.0f} g")
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--produkte", help="Pfad zu meine_produkte.csv (Standard: ./meine_produkte.csv)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("mahlzeit")
    m.add_argument("posten", nargs="+")
    m.add_argument("--ke", action="store_true", help="Kohlenhydrateinheiten zeigen")
    m.add_argument("--ke-g", type=float, default=10.0, help="Gramm KH pro KE (Standard 10; BE: 12)")
    m.add_argument("--bs", action="store_true", help="Ballaststoffe zeigen")
    m.add_argument("--zucker", action="store_true")
    m.add_argument("--salz", action="store_true")
    m.add_argument("--ziel-kcal", type=float)
    m.add_argument("--ziel-eiweiss", type=float)
    m.add_argument("--bisher-kcal", type=float)
    m.add_argument("--bisher-eiweiss", type=float)
    m.add_argument("--json", action="store_true")
    m.add_argument("--log", metavar="MAHLZEIT", nargs="?", const="")
    m.add_argument("--datum")
    s = sub.add_parser("suche")
    s.add_argument("begriff")
    s.add_argument("--limit", type=int, default=6)
    s.add_argument("--gruppe", choices=sorted(GRUPPEN))
    i = sub.add_parser("info")
    i.add_argument("code")
    r = sub.add_parser("ranking")
    r.add_argument("--nach", default="eiweiss_pro_100kcal",
                   choices=["eiweiss", "eiweiss_pro_100kcal", "ballaststoffe", "kcal_niedrig", "kcal", "zucker_niedrig"])
    r.add_argument("--gruppe", choices=sorted(GRUPPEN))
    r.add_argument("--roh", action="store_true", help="nur rohe Lebensmittel")
    r.add_argument("--top", type=int, default=15)
    b = sub.add_parser("bedarf")
    b.add_argument("--gewicht", type=float, required=True)
    b.add_argument("--geschlecht")
    b.add_argument("--alter", type=float)
    b.add_argument("--groesse", type=float)
    b.add_argument("--pal", type=float, default=1.5)
    b.add_argument("--ziel", choices=["abnehmen", "halten", "aufbauen"], default="halten")
    b.add_argument("--sport", choices=["kraft", "ausdauer", "keiner"], default="keiner")
    t = sub.add_parser("tag")
    t.add_argument("datei")
    t.add_argument("--ziel-kcal", type=float)
    a = ap.parse_args()
    if a.cmd == "bedarf":
        return cmd_bedarf(a)
    if a.cmd == "tag":
        return cmd_tag(a)
    db = DB(a.produkte)
    return {"mahlzeit": cmd_mahlzeit, "suche": cmd_suche, "info": cmd_info, "ranking": cmd_ranking}[a.cmd](db, a)


if __name__ == "__main__":
    sys.exit(main())
