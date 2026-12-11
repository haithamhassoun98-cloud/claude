---
name: ernaehrung-kalorien
description: >-
  Exakte Nährwerte (kcal, Eiweiß, Fett, Kohlenhydrate, Zucker, Ballaststoffe, Salz) für Lebensmittel –
  Obst, Gemüse, Fleisch, Fisch, Milchprodukte, Brot, Getreide, roh oder gegart – aus dem
  Bundeslebensmittelschlüssel BLS 4.0 (Max Rubner-Institut, 7.140 Lebensmittel). Erkennt verpackte
  Produkte per Barcode/EAN (Foto oder Ziffern, mit Prüfziffer-Kontrolle, Open Food Facts) und liest
  Fotos von Nährwerttabellen ab, mit automatischer Prüfung gegen Ablesefehler. Merkt sich erfasste
  Produkte. Rechnet Mahlzeiten und Tage zusammen, KE/BE, Kalorien- und Eiweißbedarf.
  Verwende diesen Skill immer, wenn jemand Nährwerte oder Kalorien wissen will, ein Foto eines
  Etiketts, einer Nährwerttabelle oder eines Barcodes schickt, eine EAN nennt, Essen protokolliert
  oder Lebensmittel vergleicht – auch ohne das Wort "Kalorien".
---

# Exakte Nährwerte: BLS, Barcode und Etikett

Ziel sind **exakte, belegbare Werte**. Jede Zahl stammt aus einer von drei Quellen, und die Quelle wird mitgenannt:

| Was | Quelle | Werkzeug |
|---|---|---|
| Lebensmittel ohne Etikett: Obst, Gemüse, Fleisch, Fisch, Eier, Milchprodukte, Brot, Getreide, Nüsse … | **BLS 4.0** (Max Rubner-Institut, amtliche deutsche Nährstoffdatenbank) | `scripts/naehrwert.py` |
| Verpacktes Produkt mit Barcode | **Open Food Facts** bzw. eigene Produktliste | `scripts/barcode.py` |
| Foto einer Nährwerttabelle | **das Etikett selbst** (hat immer Vorrang) | `scripts/etikett.py` |

Die Skripte liegen im Skill-Ordner und brauchen nur die Python-Standardbibliothek, z. B.
`python3 scripts/naehrwert.py suche "Brokkoli"`. Nicht im Kopf rechnen: Sobald Zahlen zusammenkommen,
das Skript benutzen.

## 1. Lebensmittel ohne Etikett → BLS

```bash
python3 scripts/naehrwert.py suche "Hähnchenbrust gebraten"     # Treffer + Code + Werte pro 100 g
python3 scripts/naehrwert.py info V416182                        # alle Kernwerte eines Eintrags
python3 scripts/naehrwert.py mahlzeit "Haferflocken:60g" "Milch:200ml" "Banane:1" "Heidelbeeren:80g"
```

- Ein Posten ist `Name:Menge` oder `BLS-Code:Menge`. Mengen: `150g`, `0,2 l`, `200ml`, `1 EL`, `2 Scheiben`,
  `1`, `1 groß`, `1 Dose`. Mit `#Frühstück` usw. lassen sich Mahlzeiten gruppieren.
  Gramm sind exakt. Stück, Scheibe und Löffel sind hinterlegte Durchschnittsgewichte und werden als
  `~ geschätzt` markiert.
- Alltagswörter funktionieren direkt (Brokkoli → Broccoli, Nudeln → Teigwaren, Hähnchenbrust →
  Hähnchen Brustfilet, Quark → Magerquark, Milch → Vollmilch 3,5 %). Das Skript zeigt den gewählten
  BLS-Eintrag mit Code; prüfe, ob er passt.
- **Die Zubereitung entscheidet.** Der BLS unterscheidet `roh`, `gekocht`, `gedünstet`, `gebraten ohne Fett`,
  `Konserve, abgetropft` usw. Wird „gekocht“ oder „gebraten“ genannt, gehört das in den Namen
  (`"Reis gekocht:200g"`). Ohne Angabe nimmt das Skript `roh` bzw. trocken (Packungsware). Das passt für
  Obst und Gemüse, für Fleisch, das vor dem Braten gewogen wurde, und für Nudeln oder Reis aus der Packung.
  Zu Mengen, Bratfett und essbarem Anteil siehe `references/mengen.md`.
- Meldet das Skript `? … ähnlich passend, aber andere Werte`, hängt das Ergebnis von der Variante ab
  (z. B. Gouda 30 % oder 48 % Fett i. Tr.). Dann nach Kontext wählen oder kurz nachfragen; der Code
  lässt sich direkt angeben.
- `⚠ … zu allgemein` (Käse, Wurst, Fisch, Nüsse, Müsli …): Sorte erfragen oder eine Sorte annehmen und
  die Annahme nennen.
- Steht `⚠⚠ UNVOLLSTÄNDIG` über der Tabelle, fehlen Posten in der Summe: klären und neu rechnen,
  **nie** eine unvollständige Summe als Ergebnis nennen. Eine EAN funktioniert in `mahlzeit` nur, wenn das Produkt
  gespeichert ist; sonst zuerst `barcode.py`.
- `⚠ NICHT GEFUNDEN`: Mit `suche` und einem anderen Wort probieren (`--gruppe obst|gemuese|fleisch|fisch|milch_kaese|…`).
  Bei Markenprodukten Barcode oder Etikett nutzen.
- `ranking --gruppe gemuese --nach eiweiss|eiweiss_pro_100kcal|ballaststoffe|kcal_niedrig|zucker_niedrig [--roh]`
  beantwortet Fragen wie „Welches Gemüse hat am meisten Eiweiß?“. Mit `--bs --zucker --salz` zeigt
  `mahlzeit` zusätzliche Spalten.

## 2. Barcode (Foto oder Zahl)

```bash
python3 scripts/barcode.py --bild /pfad/foto.jpg        # Foto automatisch dekodieren (falls zxing-cpp/pyzbar da ist)
python3 scripts/barcode.py 4061458229838                # Ziffern prüfen + nachschlagen
python3 scripts/barcode.py "40614582298?8"              # eine unleserliche Ziffer wird über die Prüfziffer ergänzt
```

So gehst du bei einem Barcode-Foto vor:
1. Zuerst `--bild` versuchen. Klappt das nicht (keine Bibliothek, Foto unscharf), die **Ziffern unter
   dem Strichcode** selbst vom Foto ablesen.
2. Die Prüfziffer muss stimmen (`✓`). Bei `✗` die Ziffern nochmal genau ansehen statt zu raten; oft
   verwechselt werden 1/7, 3/8, 5/6 und 0/8. Ist genau eine Stelle unlesbar, dort `?` einsetzen.
3. Produkt gefunden: Werte pro 100 g und pro Portion übernehmen. Zum Rechnen die ausgegebene Zeile
   `"Produkt:MENGE@kcal/E/F/KH/Bst#Quelle"` mit der echten Menge an `naehrwert.py mahlzeit` geben (die Quelle
   nach `#` erscheint in der Tabelle). Mit `--speichern` kommt das Produkt in die eigene Liste – das tun,
   wenn jemand das Produkt öfter isst oder darum bittet.
4. Nicht gefunden, unvollständig oder ein Code, der mit 2… beginnt (Waage/Theke): um ein Foto der
   **Nährwerttabelle** bitten → Abschnitt 3.
5. Open Food Facts ist eine Community-Datenbank. Meldet das Skript einen Widerspruch oder hat der Nutzer
   das Etikett vor sich, gilt das Etikett.

Details, Sonderfälle und Ländercodes: `references/etikett-und-barcode.md`.

## 3. Foto einer Nährwerttabelle

1. Werte aus der Spalte **pro 100 g / 100 ml** ablesen: Energie kJ und kcal, Fett, davon gesättigte
   Fettsäuren, Kohlenhydrate, davon Zucker, Ballaststoffe, Eiweiß, Salz. Dazu Portionsgröße, Produktname,
   Marke und, falls sichtbar, die EAN. Was nicht sicher lesbar ist, nicht raten, sondern nachfragen.
   Fehlen Marke oder EAN auf dem Foto, trotzdem rechnen und speichern; anbieten, sie später zu ergänzen.
2. **Immer prüfen lassen:**
   ```bash
   python3 scripts/etikett.py --name "Skyr" --marke Milsani --ean 4061458229838 \
     --kj 263 --kcal 62 --fett 0.2 --gesfett 0.1 --kh 4 --zucker 4 --eiweiss 10.7 --salz 0.08 --portion-g 125
   ```
   Das Skript prüft kJ ↔ kcal, Zucker ≤ KH, gesättigte Fettsäuren ≤ Fett, Summe ≤ 100 g und die Energie
   gegen die Makros (EU-Faktoren 4/4/9/2). Es erkennt auch typische Ablesefehler wie ein übersehenes Komma.
   Bei `FEHLER` genau diese Zeilen auf dem Foto nochmal lesen, korrigieren und neu prüfen.
3. Stehen nur Portionswerte auf dem Etikett: `--pro-portion --portion-g 30`. Gibt es Spalten für
   „zubereitet“ und „unzubereitet“, die nehmen, die zum Gegessenen passt. Bei Dosen gilt das Abtropfgewicht.
4. Mit `--speichern` landet das Produkt in `meine_produkte.csv`. `naehrwert.py` und `barcode.py` finden
   es danach per Name oder EAN (`"Skyr:1 Portion"`, `"4061458229838:150g"`).
   Biete am Ende des Chats an, die Datei herunterzuladen. Wer sie später wieder hochlädt, hat seine
   Produktliste zurück (`--produkte PFAD` oder Umgebungsvariable `NAEHRWERT_PRODUKTE`).

## 4. Antwort

1. **Ergebnis in einem Satz:** „**612 kcal**, 48 g Eiweiß, 18 g Fett, 61 g KH.“
2. **Tabelle** aus dem Skript. Kürzen ist erlaubt, Zahlen ändern nicht. BLS-Code bzw. Quelle je Zeile drinlassen.
3. **Annahmen**, nur wenn es welche gibt: geschätzte Stückgewichte, gewählte Variante, ergänztes Bratfett.
   Bei „~ geschätzt“ kurz sagen, dass Wiegen die Zahl exakt macht.
4. **Quelle:** „Werte: Max Rubner-Institut, BLS 4.0“, bzw. „Etikett“ oder „Open Food Facts“.

Exakt heißt ehrlich. Rechne mit den vorhandenen Werten. Wo etwas fehlt oder geschätzt ist, sag es an
genau dieser Stelle, statt die ganze Antwort mit Spannen zu verwässern. Die natürliche Schwankung bei
Obst und Gemüse (Sorte, Reife) liegt bei etwa ±10 %; das nur erwähnen, wenn jemand nach der Genauigkeit fragt.

## 5. Protokoll, Ziele, Gesundheit

- **Tagesverlauf:** `--ziel-kcal 2000 --bisher-kcal 850` bzw. `--ziel-eiweiss 140 --bisher-eiweiss 60` zeigt den
  Rest. `--log Frühstück --datum 2026-12-11` gibt CSV-Zeilen aus, `naehrwert.py tag protokoll.csv` wertet sie aus.
- **Bedarf:** `naehrwert.py bedarf --geschlecht m --alter 35 --gewicht 90 --groesse 180 --pal 1.5 --ziel abnehmen --sport kraft`.
  PAL, Sportverbrauch, Eiweiß und Sicherheitsgrenzen stehen in `references/ziele-und-gesundheit.md`.
  **Diese Datei lesen, bevor du Ziele vorschlägst.**
- **Diabetes:** KE/BE mit `--ke` (1 KE = 10 g KH; für BE `--ke-g 12`). **Nenne nie Insulindosen,
  KE-Faktoren oder Korrekturen**, auch nicht „ungefähr“. Die Dosis legt das Diabetesteam fest; im Notfall
  den ärztlichen Bereitschaftsdienst 116 117 oder den Notruf.
- Bei Schwangerschaft, Kindern, Essstörungen, Nierenerkrankungen oder Untergewicht keine Kalorienziele
  vorgeben, sondern auf Fachleute verweisen.

## Daten und Lizenz

`data/bls.csv` ist ein Auszug aus dem Bundeslebensmittelschlüssel: Energie, Makronährstoffe, Zucker,
Ballaststoffe, gesättigte Fettsäuren, Salz, Alkohol und Wasser pro 100 g essbarem Anteil.
Quelle: Max Rubner-Institut (2025): Bundeslebensmittelschlüssel (BLS), Version 4.0 – Deutsche
Nährstoffdatenbank. Karlsruhe. DOI: 10.25826/Data20251217-134202-0. Lizenz: CC BY 4.0
(siehe `data/QUELLEN.md`). Werden Ergebnisse weitergegeben, das MRI als Quelle nennen.
