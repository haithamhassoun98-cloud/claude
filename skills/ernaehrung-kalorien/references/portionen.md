# Mengen richtig einschätzen

Die konkreten Stückgewichte (Apfel, Semmel, Scheibe Gouda, EL Öl, Halbe Bier …) stehen in
`data/portionen.csv` und werden von `naehrwert.py` automatisch genutzt. Hier steht das Wissen,
das man *zum Deuten* der Angaben braucht.

## Belegte Brötchen & Brote (übliche Mengen)

Gilt pro **ganzem Brötchen** (= 2 belegte Hälften) bzw. pro **Scheibe Brot**:

| Belag | pro Brötchen (2 Hälften) | pro Scheibe Brot |
|---|---:|---:|
| Butter / Margarine | 10 g | 5–8 g |
| Käse (Scheiben) | 2–3 Scheiben = 40–60 g | 1–2 Scheiben = 25–40 g |
| Wurst / Schinken | 3–4 Scheiben = 50–60 g | 2 Scheiben = 30–40 g |
| Salami | 6–8 Scheiben = 50–70 g | 3–4 Scheiben = 30 g |
| Nuss-Nougat-Creme / Marmelade | 25–30 g | 15–20 g |
| Frischkäse / Quark | 30–40 g | 20–25 g |
| Leberwurst / Mett | 40–50 g | 25 g |

"Ein Brötchen mit Butter und Käse" → 1 Brötchen, 10 g Butter, 2 Scheiben Käse. Annahme nennen.

## Roh oder gegart?

| Lebensmittel | roh → gegart |
|---|---|
| Nudeln | × 2,2–2,5 |
| Reis | × 2,5–3 |
| Couscous / Bulgur | × 2,5 |
| Haferflocken (Porridge mit Wasser) | × 3–4 |
| Linsen / getrocknete Hülsenfrüchte | × 2,5 |
| Fleisch / Geflügel | × 0,65–0,75 |
| Fisch | × 0,8 |
| Kartoffeln (gekocht) | × 1,0 |
| Spinat / Pilze (gedünstet) | × 0,5 |

Faustregel: Nudeln/Reis/Haferflocken werden meist **trocken** gewogen (Packungsangabe, "125 g
Nudeln"), Fleisch meist **roh**. Wer "eine Portion Nudeln" auf dem Teller beschreibt, meint gegart.
In der Datenbank gibt es für Nudeln, Reis und Linsen beide Varianten – die passende wählen.

## Fett beim Zubereiten – der häufigste vergessene Posten
- Anbraten in der Pfanne: ~10 g Öl pro Portion (davon bleiben ca. 70–80 % im Essen)
- Paniertes Schnitzel selbst gebraten: nimmt 10–15 g Fett auf (in "Schnitzel paniert (gebraten)" schon enthalten)
- Gemüse "mit Butter" / Bratkartoffeln: 10–15 g Fett pro Portion
- Salatdressing mit Öl: 10–15 g Öl pro Portion; Joghurtdressing ~40 kcal
- Sahnesoße: 100 ml Soße mit Sahne ≈ 150–250 kcal

Wenn der Nutzer "angebraten" oder "in der Pfanne" sagt und kein Fett nennt: 1 EL Öl ergänzen und als Annahme nennen.

## Wenn "klein / groß" fehlt
Immer **mittel** annehmen. Bei Männern mit Sportziel und "großem Hunger" eher die größere
Portion, aber nie stillschweigend – Annahme nennen, dann kann der Nutzer korrigieren.

## Regionale Maße (AT/CH/DE)
- Bier: Halbe = 0,5 l, Maß = 1 l, Seidel (AT) = 0,3 l, Krügerl (AT) = 0,5 l, Stange (CH/Kölsch) = 0,2–0,3 l
- Wein: Achterl = 0,125 l, Viertel(e) = 0,25 l, Schoppen = 0,25 l (Pfalz: 0,5 l!)
- Gespritzter (AT) = Wein + Soda 1:1 → kcal halbieren
- Stamperl / Pinnchen / Kurzer = 2 cl
