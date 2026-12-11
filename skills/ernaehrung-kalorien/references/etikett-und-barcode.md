# Nährwert-Etiketten und Barcodes richtig lesen

## Barcode (EAN) vom Foto
1. **Ziffern ablesen:** Die Zahl steht direkt unter den Strichen (EAN-13: 1 + 6 + 6 Ziffern, EAN-8: 4 + 4).
   Alle Ziffern lesen, auch die kleine erste Ziffer links außen.
2. **Prüfen:** Mit `barcode.py <EAN>` prüfen. Die letzte Ziffer ist eine Prüfziffer, deshalb fällt
   ein falsch gelesener Wert sicher auf („Prüfziffer müsste X sein“).
   - Bei einer falschen Prüfziffer das Foto nochmal genau ansehen. Häufige Verwechslungen: 1↔7, 3↔8, 5↔6, 0↔8, 2↔7.
   - Ist **genau eine** Ziffer nicht lesbar, setze `?` an ihre Stelle (`"40004170250?5"`).
     Das Skript ergänzt sie dann eindeutig.
   - Sind zwei oder mehr Ziffern unlesbar: nach einem schärferen Foto fragen oder die Nährwerttabelle fotografieren lassen.
3. **Automatisch dekodieren:** Liegt das Foto als Datei vor, versuche zuerst `barcode.py --bild FOTO`.
   Das braucht `zxing-cpp` oder `pyzbar`; ohne Bibliothek meldet das Skript das und du liest die Ziffern selbst ab.
   Lässt sich das Paket installieren (`pip install zxing-cpp`), lohnt es sich.
4. **Codes, die mit 2 beginnen** (z. B. 21…, 28…) sind interne Waagen-/Theken-Etiketten mit Preis
   oder Gewicht. Sie stehen in keiner Datenbank. Dann die Nährwerttabelle auf dem Etikett nutzen oder
   das Lebensmittel im BLS suchen. Oft ist auch das Gewicht auf dem Etikett aufgedruckt.
5. **Ländercode:** 400–440 bedeutet GS1 Deutschland, 900–919 Österreich, 760–769 Schweiz. Das ist das
   Land der Registrierung, nicht unbedingt das Herkunftsland.

## Nährwerttabelle (EU-Lebensmittelinformationsverordnung, LMIV)
Die Pflichtangaben stehen immer in dieser Reihenfolge, pro 100 g bzw. 100 ml:

| Zeile auf dem Etikett | Parameter in `etikett.py` |
|---|---|
| Energie / Brennwert … kJ / … kcal | `--kj`, `--kcal` (kJ ist immer die größere Zahl, ≈ 4,2 × kcal) |
| Fett | `--fett` |
| – davon gesättigte Fettsäuren | `--gesfett` |
| Kohlenhydrate | `--kh` |
| – davon Zucker | `--zucker` |
| Ballaststoffe (freiwillig) | `--ballaststoffe` |
| Eiweiß | `--eiweiss` |
| Salz | `--salz` |

Optional stehen darunter Vitamine, Mineralstoffe, „mehrfach ungesättigte Fettsäuren“ oder „mehrwertige
Alkohole“ (Polyole). Für die Rechnung werden sie nicht gebraucht. Polyole erklären aber, warum kcal und
Makros bei zuckerfreien Produkten oder Proteinriegeln nicht genau zusammenpassen.

### Typische Stolperfallen
- **Spalten:** Oft stehen nebeneinander „pro 100 g“, „pro Portion (z. B. 30 g)“ und „% RI*“.
  Immer die 100-g-Spalte nehmen. Gibt es nur Portionswerte: `--pro-portion --portion-g N`. Die % RI-Spalte
  (Referenzmenge für Erwachsene) ignorieren.
- **„zubereitet“ und „unzubereitet“:** Bei Suppen, Pudding- und Kakaopulver, Müsli mit Milch oder
  Fertiggerichten gibt es oft zwei Spalten. Die Spalte nehmen, die zu dem passt, was gewogen bzw. gegessen
  wurde. Im Zweifel nachfragen.
- **Abtropfgewicht:** Bei Dosen und Gläsern (Thunfisch, Mais, Bohnen, Gurken) beziehen sich die Nährwerte
  meist auf den abgetropften Inhalt. Für die Menge das Abtropfgewicht nehmen, nicht das Füllgewicht.
- **pro 100 ml:** Getränke und Milch werden pro 100 ml angegeben; die Rechnung setzt 1 ml ≈ 1 g.
  Öl steht pro 100 ml oder 100 g, das Skript rechnet bei ml mit 0,92 g/ml.
- **Kommas:** „1,5 g“ wird schnell als „15 g“ gelesen und „<0,5 g“ als „5 g“. Ein „<0,5“ oder „Spuren“
  als 0 eintragen.
- **Mehrsprachige Etiketten** (häufig in der Schweiz und bei Importware): Fat/Matières grasses/Grassi = Fett;
  Carbohydrate/Glucides/Carboidrati = KH; Sugars/Sucres/Zuccheri = Zucker; Protein/Protéines/Proteine = Eiweiß;
  Salt/Sel/Sale = Salz; Fibre/Fibres alimentaires/Fibre = Ballaststoffe.
- **Unscharfes oder abgeschnittenes Foto:** Werte, die nicht sicher lesbar sind, nicht raten. Für genau
  diese Zeile nachfragen oder ein neues Foto erbitten. Die anderen Werte trotzdem prüfen.

### Prüfen, bevor gerechnet wird
`etikett.py` prüft automatisch:
- passen kJ und kcal zusammen (Verhältnis 4,184)?
- ist Zucker ≤ Kohlenhydrate und gesättigte Fettsäuren ≤ Fett?
- ist die Summe der Nährstoffe ≤ 100 g?
- passen die kcal zu Eiweiß × 4 + KH × 4 + Fett × 9 + Ballaststoffe × 2 (EU-Faktoren)?
- deutet ein Abweichungsmuster auf einen Kommafehler hin (z. B. Eiweiß 70 statt 7)?

Bei „FEHLER“: Genau die genannten Zeilen nochmal auf dem Foto ablesen und erneut prüfen. Nicht einfach
weiterrechnen. Bei einem bloßen Hinweis (z. B. Polyole) ist das Etikett meist korrekt.

## Speichern für später
Mit `--speichern` landet das Produkt in `meine_produkte.csv` (EAN, Name, Marke, Werte pro 100 g,
Portionsgröße). `naehrwert.py` und `barcode.py` suchen dort zuerst. Ein Produkt, das einmal erfasst ist,
wird beim nächsten Scan oder bei Nennung des Namens sofort erkannt.
In claude.ai bleibt die Datei nur innerhalb des Chats erhalten. Biete sie deshalb zum Download an. Wer
sie in einem neuen Chat oder Projekt wieder hochlädt, hat alle eigenen Produkte wieder.
