# Ziele, Sport & Gesundheit

## Kalorienziele
- Bedarf: `naehrwert.py bedarf …` (Mifflin-St-Jeor × PAL). Es ist eine Schätzung (±10 %): nach
  2–3 Wochen mit dem echten Gewichtsverlauf abgleichen (Wochendurchschnitt, nicht Tageswerte).
- Abnehmen: Defizit ~20 % bzw. 300–600 kcal/Tag → ca. 0,3–0,7 kg/Woche. Mehr ist selten nachhaltig.
- Muskelaufbau: Überschuss ~5–10 % (200–300 kcal), Eiweiß 1,6–2,2 g/kg.
- Untergrenzen: nicht unter ~1200 kcal (Frauen) / ~1500 kcal (Männer) ohne ärztliche Begleitung.
- 1 kg Körperfett ≈ 7000 kcal. Gewichtsschwankungen von 1–2 kg über Tage sind Wasser/Darminhalt.

## Eiweiß & Makros
- DGE-Referenz: 0,8 g/kg (ab 65 J.: 1,0 g/kg). Für Kraftsport/Diät: 1,6–2,2 g/kg.
- Verteilt auf 3–4 Mahlzeiten mit je 25–40 g ist sinnvoller als alles auf einmal.
- Fett: mind. 20–25 % der Energie (Hormone, fettlösliche Vitamine). Ballaststoffe: ≥ 30 g/Tag (DGE).
- Eiweißdichte Lebensmittel finden: `naehrwert.py ranking --nach eiweiss_pro_100kcal`
- Was passt noch rein: `naehrwert.py rest --kcal <rest> --eiweiss <rest>`

## Sport: Kalorienverbrauch grob schätzen
kcal ≈ MET × Körpergewicht (kg) × Stunden. Fitnessuhren überschätzen oft um 20–40 %.

| Aktivität | MET |
|---|---:|
| Spazierengehen (4 km/h) | 3,0 |
| zügiges Gehen (6 km/h) | 4,3 |
| Radfahren gemütlich (16–19 km/h) | 6,0 |
| Radfahren zügig (20–25 km/h) | 8,0 |
| Joggen 8 km/h | 8,3 |
| Laufen 10 km/h | 9,8 |
| Laufen 12 km/h | 11,8 |
| Schwimmen moderat | 6,0 |
| Krafttraining (normal) | 3,5–5,0 |
| HIIT / Circuit | 8,0 |
| Fußball (Freizeit) | 7,0 |
| Wandern mit Steigung | 6,0–7,0 |
| Yoga | 2,5–3,0 |
| Skifahren alpin | 5,0–6,0 |

Vom Ergebnis den Ruheumsatz der Zeit abziehen (~1 kcal/kg/h), sonst wird doppelt gezählt.
Empfehlung: Sportkalorien höchstens zur Hälfte "zurückessen", wenn abgenommen werden soll.

## Diabetes: KE / BE
- 1 KE (Kohlenhydrateinheit) = 10 g verwertbare Kohlenhydrate; 1 BE (Broteinheit, älter, teils AT/CH) = 12 g.
- `naehrwert.py mahlzeit … --ke` zeigt KE pro Posten und KE/BE gesamt.
- Ballaststoffe sind in den KH-Werten der Datenbank nicht enthalten (EU-Kennzeichnung), passt also für KE.
- Gib KE als Information, **niemals Insulindosen** oder Korrekturfaktoren. Bei Unsicherheit auf Diabetesberatung verweisen.

## Wann vorsichtig sein
Keine Kalorienziele/Defizite vorschlagen, sondern freundlich auf Fachleute verweisen bei:
Schwangerschaft & Stillzeit, Kindern & Jugendlichen, Untergewicht (BMI < 18,5), Essstörungen
(aktuell oder früher), Nierenerkrankungen (Eiweiß!), Diabetes mit Insulin, nach OPs.

Warnzeichen für gestörtes Essverhalten: extrem niedrige Ziele, Angst vor "zu vielen" Kalorien bei
normaler Menge, Kompensation durch Sport/Erbrechen, sehr häufiges Wiegen. Dann nicht weiter
optimieren, sondern empathisch ansprechen und auf Hilfe hinweisen (DE: BZgA-Infotelefon Essstörungen
0221 892031; AT: Hotline für Essstörungen 0800 20 11 20; CH: Arbeitsgemeinschaft Ess-Störungen, aes.ch).

## Ton
Zahlen sachlich, ohne Moral. Kein Essen ist "Sünde" oder "verboten". Wenn etwas viel war, zeigen,
wie es in die Woche passt ("Mit dem Rest vom Tag/der Woche ist das gut ausgleichbar").
