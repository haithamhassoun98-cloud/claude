# Marken, Eigenmarken & Ketten

## Eigenmarken → Händler (hilft bei der Open-Food-Facts-Suche)

| Händler | Eigenmarken (Auswahl) |
|---|---|
| Aldi Nord / Süd | Milsani (Milchprodukte), Golden Seafood, Gut Bio, Lyttos (griech.), GOURMET, Moser Roth (Schokolade), Choceur, Knusperone, Meine Metzgerei, Mamia, Rio d'Oro, Ombra |
| Lidl | Milbona (Milch), Pilos (AT), Chef Select, Deluxe, Crownfield (Müsli), Solevita (Säfte), Freeway (Getränke), Dulano (Wurst), Sondey (Gebäck), Fin Carré (Schokolade), Vemondo (vegan), High Protein (Milbona) |
| Rewe / Penny | Ja!, REWE Beste Wahl, REWE Bio, REWE Feine Welt, Penny: Mühlenhof, Food for Future |
| Edeka / Netto / Marktkauf | Gut & Günstig, Edeka (Hausmarke), Edeka Bio, Edeka Herzstücke, Netto: Marken-Discount |
| Kaufland | K-Classic, K-Bio, K-to-go, K-Take it Veggie, K-Favourites, K-Purland (Fleisch) |
| dm / Rossmann | dmBio, Sportness (dm, Proteinprodukte), Rossmann: enerBiO, Alnatura (auch bei dm/Edeka) |
| Österreich | Spar: S-Budget, Spar Natur*pur; Billa/Merkur: Clever, Ja! Natürlich; Hofer = Aldi Süd (Milfina, Zurück zum Ursprung) |
| Schweiz | Migros: M-Budget, M-Classic, Sélection, Bio; Coop: Prix Garantie, Naturaplan, Qualité & Prix, Fine Food |

**Suchtipp OFF:** Marke + Produktart + Sorte ("milbona skyr vanille"). Kein Treffer → ohne Marke
mit `--land alle` suchen oder den Kategoriewert aus `naehrwert.py suche` nehmen. Eigenmarken-Rezepte
unterscheiden sich vom Markenprodukt meist nur wenig (±10 %).

**Barcode-Hinweise:** Deutsche EANs beginnen meist mit 40–44, österreichische mit 90–91, Schweizer mit 76.
Aldi/Lidl-Eigenmarken haben oft wechselnde EANs – bei "kein Treffer" Namenssuche probieren.

## Ketten-Gastronomie
Ketten veröffentlichen ihre Nährwerte – die offiziellen Zahlen schlagen jede Schätzung.
Mit Websuche/Web-Fetch nach "<Kette> Nährwerte <Produkt>" bzw. "<Kette> Nährwerttabelle PDF" suchen:
McDonald's, Burger King, KFC, Subway, Nordsee, Vapiano, L'Osteria, dean&david, Starbucks, Tchibo,
Backwerk, Ditsch, Kamps, Le Crobag, Hans im Glück, Peter Pane, Domino's, Pizza Hut, Five Guys,
Coffee Fellows, Nespresso-Rezepte, Mensen (viele Studierendenwerke geben kcal an).
Gibt es keinen Webzugang: Gericht-Schätzung aus `data/gerichte.csv` (z. B. "Big Burger", "Chicken Nuggets") nutzen.

## Theke & Bäcker
Bäckereien und Metzgereien müssen lose Ware nicht mit Nährwerten kennzeichnen (Allergene ja).
Daher immer die Richtwerte der Datenbank nutzen. Große Bäckerei-Ketten (Kamps, Backwerk, Le Crobag,
Ditsch, Wiener Feinbäcker, Ströck/Anker in AT) haben teils Online-Nährwerte – mit Web-Fetch prüfen, wenn genau gewünscht.
