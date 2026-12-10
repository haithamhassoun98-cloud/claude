---
name: ernaehrung-kalorien
description: >-
  Kalorien- und Nährwertrechner für den deutschsprachigen Raum (DE/AT/CH). Berechnet kcal, Eiweiß, Fett, Kohlenhydrate und Ballaststoffe für Mahlzeiten, Einkäufe und ganze Tage – für verpackte Produkte aus deutschen Supermärkten (Aldi, Lidl, Rewe, Edeka, Kaufland, dm, Rossmann; per Barcode/EAN oder Produktname über Open Food Facts) UND für Lebensmittel ohne Nährwertangabe: loses Obst und Gemüse, Brot und Brötchen vom Bäcker, Fleisch/Wurst/Käse von der Theke, Imbiss, Restaurant, selbstgekochte Gerichte. Verwende diesen Skill immer, wenn jemand wissen will, wie viele Kalorien oder Makros etwas hat, eine Mahlzeit oder einen Tag protokollieren will, Lebensmittel vergleicht, einen Barcode nennt, Portionsgrößen schätzen muss ("ein Apfel", "eine Scheibe Brot", "ein Döner") oder seinen Kalorienbedarf wissen möchte – auch wenn die Wörter "Skill", "Nährwert" oder "Kalorien" nicht fallen (z. B. "was hab ich heute so gegessen: …", "ist Skyr besser als Quark?", "wie viel Eiweiß hat mein Frühstück?").
---

# Ernährung & Kalorien (DACH)

Ziel: verlässliche, nachvollziehbare Nährwerte für das, was Menschen in Deutschland, Österreich und der Schweiz tatsächlich essen – inklusive allem, auf dem kein Nährwertetikett klebt. Jede Zahl soll eine Quelle haben, und Schätzungen sollen als Schätzungen erkennbar sein. Menschen treffen mit diesen Zahlen Entscheidungen (Abnehmen, Muskelaufbau, Diabetes), deshalb ist Ehrlichkeit über Genauigkeit wichtiger als scheinbare Präzision.

## Ablauf

### 1. Lebensmittel und Mengen erfassen
Zerlege die Eingabe in einzelne Posten mit Menge. Rechne alles in **Gramm (bzw. ml) essbaren Anteil** um:
- Stückangaben ("1 Apfel", "2 Eier", "1 Brötchen", "1 EL Öl") → `references/portionen.md`
- Roh vs. gekocht: Nudeln, Reis, Fleisch etc. verändern ihr Gewicht beim Garen. Frag nach oder nimm an, was üblich ist, und sag es dazu. Umrechnungsfaktoren stehen in `references/portionen.md`.
- Fehlt eine Menge völlig, nimm eine übliche Portion an und nenne die Annahme – statt erst nachzufragen. Nur wenn die Menge das Ergebnis drastisch verändert (z. B. "Nudeln" ohne jede Angabe) und der Nutzer offensichtlich genau rechnen will, kurz nachfragen.

### 2. Die richtige Quelle wählen

| Was ist es? | Quelle |
|---|---|
| Verpacktes Markenprodukt, Barcode/EAN, Eigenmarke (Milsani, Ja!, Gut & Günstig, K-Classic …) | `scripts/off_lookup.py` (Open Food Facts) |
| Grundnahrungsmittel ohne Etikett: Obst, Gemüse, Kartoffeln, Eier, Fleisch, Fisch, Brot vom Bäcker, Käse/Wurst von der Theke, Nüsse, Öle | `references/lebensmittel.md` (Richtwerte, an BLS/Standardwerten orientiert) |
| Fertige Gerichte, Imbiss, Bäckerei-Snacks, Restaurant, Getränke | `references/gerichte.md`; bei Selbstgekochtem lieber in Zutaten zerlegen |
| Nichts davon passt | Gib eine begründete Schätzung aus einem ähnlichen Lebensmittel ab und kennzeichne sie deutlich |

**Open Food Facts nutzen:**
```bash
python3 scripts/off_lookup.py barcode 4000417025005
python3 scripts/off_lookup.py suche "milsani skyr natur" --limit 5
```
Das Skript gibt Nährwerte pro 100 g und – falls vorhanden – pro Portion aus. Open Food Facts ist eine Community-Datenbank: Prüfe, ob die Werte plausibel sind (z. B. ergibt 4·Eiweiß + 4·KH + 9·Fett ungefähr die kcal?). Bei mehreren Treffern nimm den, der am besten zu Marke und Sorte passt, und nenne den Produktnamen, damit der Nutzer es kontrollieren kann. Wenn das Skript keine Internetverbindung bekommt, versuche die Websuche/Web-Fetch-Tools (z. B. `https://world.openfoodfacts.org/api/v2/product/<EAN>.json`); wenn auch das nicht geht, nutze die Richtwerte für die Produktkategorie aus `references/lebensmittel.md` und sag, dass es ein Kategoriewert ist.

Wenn der Nutzer die Nährwerttabelle vom Etikett abtippt oder ein Foto schickt, haben diese Werte immer Vorrang.

### 3. Rechnen
Für mehr als zwei Posten rechne mit dem Skript, damit Summen stimmen:
```bash
python3 scripts/rechner.py <<'EOF'
[
  {"name": "Apfel", "gramm": 150, "kcal": 54, "eiweiss": 0.3, "fett": 0.2, "kh": 12.0, "ballaststoffe": 2.0, "quelle": "Richtwert"},
  {"name": "Milsani Skyr natur", "gramm": 250, "kcal": 63, "eiweiss": 11, "fett": 0.2, "kh": 4.0, "ballaststoffe": 0, "quelle": "OFF 4061458..."}
]
EOF
```
Die Nährwerte im JSON sind **pro 100 g**. Für Posten, die nur als ganze Portion bekannt sind (Gerichte und Getränke aus `references/gerichte.md`, z. B. "1 Döner", "1 Latte Macchiato"), schreib stattdessen `"portion": "1 Stück"` und die Werte **für die ganze Portion** (kein `gramm`). Das Skript gibt eine fertige Markdown-Tabelle mit Summe aus.

**Welche Quelle hat Vorrang?** Steht ein Gericht/Getränk als Ganzes in `references/gerichte.md` und kennt der Nutzer die Zutaten nicht genau (Café, Imbiss, Bäcker-Snack), nimm den Portionswert. Hat er selbst gekocht oder Zutaten genannt, rechne über die Zutaten.

### 4. Antwort formatieren
Antworte auf Deutsch (oder in der Sprache des Nutzers) mit:

1. **Tabelle**: Lebensmittel | Menge | kcal | Eiweiß | Fett | KH | Quelle – plus Summenzeile. Die Ballaststoffe-Spalte aus dem Skript kannst du weglassen, außer der Nutzer interessiert sich dafür (Verdauung, Sättigung, Ballaststoffziel ~30 g/Tag).
2. **Annahmen** in 1–3 kurzen Stichpunkten (z. B. "Apfel mittelgroß ≈ 150 g essbar", "Nudeln als Trockengewicht gerechnet").
3. Optional ein kurzer, hilfreicher Hinweis – nur wenn er wirklich etwas bringt (z. B. größter Kalorientreiber, Eiweißanteil im Verhältnis zum Ziel).

Runde sinnvoll: kcal auf ganze Zahlen, Makros auf ganze Gramm (unter 10 g eine Nachkommastelle). Bei Schätzungen (Restaurant, Imbiss) lieber eine Spanne angeben ("ca. 650–800 kcal") als eine falsche Punktzahl.

Quellen-Kürzel: `OFF` (Open Food Facts, mit Produktname), `Richtwert` (references/lebensmittel.md), `Gericht-Schätzung` (references/gerichte.md), `Etikett` (vom Nutzer), `Schätzung` (eigene Ableitung).

## Vergleiche
Bei "Was ist besser: A oder B?" vergleiche pro 100 g **und** pro realistischer Portion, und beziehe dich auf das Ziel des Nutzers (abnehmen → kcal-Dichte und Sättigung; Muskelaufbau → Eiweiß pro 100 kcal). Kein Lebensmittel ist "gut" oder "schlecht" – zeig die Zahlen und die Abwägung.

## Tagesbedarf berechnen
Wenn jemand seinen Bedarf wissen will, nutze `scripts/rechner.py bedarf` (Mifflin-St-Jeor × PAL-Faktor):
```bash
python3 scripts/rechner.py bedarf --geschlecht w --alter 32 --gewicht 68 --groesse 170 --pal 1.5 --ziel abnehmen
```
PAL-Werte: 1,2 fast nur sitzend · 1,4 Bürojob, wenig Bewegung · 1,6 Bürojob + 2–3× Sport/Woche oder stehender Beruf · 1,8 körperliche Arbeit oder tägliches Training · 2,0+ Leistungssport. Ziel `abnehmen` = −20 %, `aufbauen` = +10 %, `halten` = ±0. Eiweißempfehlung: DGE-Basis 0,8 g/kg; bei Kraftsport/Diät üblich 1,6–2,2 g/kg.

Das sind Schätzwerte für gesunde Erwachsene. Bei Schwangerschaft, Stillzeit, Kindern, Essstörungen, Diabetes, Nierenerkrankungen oder Untergewicht keine Kalorienziele vorgeben, sondern auf ärztliche bzw. ernährungstherapeutische Beratung verweisen. Nicht unter ca. 1200 kcal (Frauen) bzw. 1500 kcal (Männer) als Ziel empfehlen.

## Protokoll über den Tag
Wenn der Nutzer mehrere Mahlzeiten im Lauf eines Gesprächs meldet, führe eine laufende Tagessumme fort und zeige nach jeder Mahlzeit kurz: diese Mahlzeit + bisheriger Tag (+ Rest bis zum Ziel, falls bekannt).
