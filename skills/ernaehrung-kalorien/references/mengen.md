# Mengen exakt erfassen

Die BLS-Werte sind exakt pro 100 g. Die Genauigkeit des Ergebnisses hängt deshalb fast nur noch an der
**Menge** und an der **richtigen Zubereitungsform**.

## Roh, trocken oder gegart? Den passenden BLS-Eintrag wählen
Der BLS hat für die meisten Lebensmittel getrennte Einträge: `roh`, `gekocht`, `gedünstet`, `gebraten ohne
Fett (Pfanne/Ofen)`, `gegrillt`, `Konserve, abgetropft`, `tiefgefroren` … Der Eintrag muss zu dem passen,
was gewogen wurde.

| gewogen wurde … | BLS-Eintrag |
|---|---|
| Nudeln/Reis/Haferflocken/Linsen aus der Packung | `… roh` bzw. ohne Zusatz (trocken) |
| Nudeln/Reis auf dem Teller | `… gekocht` |
| Fleisch/Fisch vor dem Braten | `… roh` |
| Fleisch/Fisch nach dem Braten | `… gebraten ohne Fett` + das Bratfett extra |
| Gemüse roh geschnitten | `… roh` |
| Gemüse fertig gegart | `… gekocht` / `gedünstet` / `gegrillt` |

Gegrilltes, gebratenes oder geröstetes Gemüse verliert viel Wasser (Zucchini, Paprika, Aubergine, Pilze bis ~50 %).
Die Einträge „gegrillt“/„gebraten“ gelten pro 100 g **fertigem** Gemüse. Wurde roh gewogen, den `roh`-Eintrag
nehmen (plus Öl). Ist unklar, wann gewogen wurde, kurz nachfragen – der Unterschied kann das Doppelte sein.

Umrechnung roh → gegart (nur falls jemand gemischt angibt): Nudeln × 2,2–2,5 · Reis × 2,5–3 ·
Couscous/Bulgur × 2,5 · Linsen × 2,5 · Fleisch/Geflügel × 0,65–0,75 · Fisch × 0,8 · Spinat/Pilze × 0,5.
Besser ist es, direkt den passenden BLS-Eintrag zu nehmen, statt umzurechnen.

## Fett beim Zubereiten
Die Einträge „gebraten ohne Fett“ enthalten **kein** Bratfett. Wurde in Öl oder Butter gebraten,
das Fett als eigenen Posten ergänzen (Annahme nennen):
- Pfanne: ~5–10 g Öl pro Portion bleiben im Essen (1 EL Öl = 10 g ≈ 90 kcal)
- Salatdressing mit Öl: 10–15 g Öl pro Portion

## Stück, Scheibe, Löffel
`naehrwert.py` kennt Stückgewichte für gängiges Obst und Gemüse, Eier, Brot und Brötchen sowie
Löffelmaße (`suche` zeigt sie an). Sie sind als „~ geschätzt“ markiert. Wer exakt sein will, wiegt:
schon eine Küchenwaage macht das Ergebnis genauer als jede Datenbank. Ist kein Stückgewicht
hinterlegt, fragt das Skript nach Gramm. Dann nachfragen oder eine begründete Schätzung als Annahme nennen.

## Essbarer Anteil
BLS-Werte beziehen sich auf den **essbaren Anteil** (Banane ohne Schale, Apfel ohne Kerngehäuse, Fleisch
ohne Knochen). Die Stückgewichte im Skript sind ebenfalls essbare Anteile. Wer mit Schale oder Knochen
wiegt, rechnet ungefähr ab: Banane −35 %, Orange/Mandarine −30 %, Apfel −10 %, Avocado −30 %,
Hähnchenschenkel mit Knochen −30 %.
