# Netzentgelte Österreich

Offene, versionierte Daten zu den **Strom-Netzentgelten**, den **Ermäßigungen für Energiegemeinschaften** und den **Abgaben** in Österreich – direkt aus den Verordnungen übertragen, jeder Wert mit „gültig ab“, Quelle und Prüfstand.

Gedacht für Abrechnungs- und Vergleichsprogramme von Energiegemeinschaften (z. B. [eegabrechnung](https://github.com/lutzerb/eegabrechnung-public)), die nicht jedes Jahr selbst die Verordnung abtippen wollen.

## Abrufen

Veröffentlicht über GitHub Pages (feste Adressen, nur lesen, kein Schlüssel nötig):

| Datei | Inhalt |
|-------|--------|
| `v1/index.json` | Version, Stand (letzte Prüfung), letzte Änderung, Liste der Dateien und Quellen |
| `v1/netzentgelte.json` | Netznutzungs-, Netzverlust- und Leistungsentgelte je Netzbereich und Netzebene |
| `v1/eeg-reduktionen.json` | Abschläge auf das Netznutzungsentgelt für Energiegemeinschaften |
| `v1/abgaben.json` | Elektrizitätsabgabe, Erneuerbaren-Förderbeitrag und -pauschale |
| `v1/netzbetreiber.json` | Netzbetreiber-Nummer (Stellen 3–8 der Zählpunktnummer, z. B. `AT002000` = Netz Niederösterreich) → Netzbereich |

Adresse: `https://jakobanger-gewozu.github.io/netzentgelte-at/v1/index.json`

Empfehlung für Programme: einmal täglich `index.json` holen, bei neuer `version` die Dateien laden, lokal speichern und bei einem Ausfall mit dem letzten Stand weiterrechnen.

## Regeln für die Daten

- **Nichts wird überschrieben.** Ändert sich ein Wert – auch mitten im Jahr –, kommt ein neuer Eintrag mit neuem `gueltig_ab` dazu; der alte bekommt `gueltig_bis`. Vergangene Monate werden so immer mit dem damals gültigen Wert gerechnet.
- **Jeder Wert hat eine Quelle**: Bundesgesetzblatt-Nummer, Paragraf/Anlage, Link.
- **`status`**: `in_kraft` (kundgemacht) oder `entwurf` (Begutachtungsentwurf, nur zur Vorschau). Programme sollen `entwurf` nur verwenden, wenn sie das ausdrücklich wollen.
- **Einheiten** stehen im Feldnamen: `_ct_kwh` = Cent je kWh netto, `_eur_kw_jahr` = Euro je kW und Jahr netto, `_eur_jahr` = Euro je Jahr netto, `_pct` = Prozent.
- **Leistungspreis**: `leistungspreis_ct_kw` mit `leistungspreis_zeitraum` – bis 2026 (SNE-V 2018) je kW und **Jahr**, ab 2027 (SNT-V 2027) je kW und **Monat**.
- **Abgaben** (`abgaben.json`): `art`, `wert`, `einheit` (`ct_kwh`, `eur_kw_jahr`, `eur_zaehlpunkt_jahr`), optional `netzebene` (1 steht beim Förderbeitrag für Netzebene 1 und 2), `messart` und `variante` (Elektrizitätsabgabe 2026: `haushalt` 0,1 ct/kWh, `sonstige` 0,82 ct/kWh).
- **Nur amtliche Werte.** Daten aus dem E-Control-Tarifkalkulator (Lieferantenpreise, berechnete Netzkosten) gehören **nicht** hierher – deren Weitergabe ist laut Nutzungsbedingungen nicht erlaubt.

## Netzbetreiber und Netzbereich

Die Netzentgelte gelten je **Netzbereich**, nicht je Netzbetreiber. Fast überall ist der Netzbereich das
Bundesland; eigene Netzbereiche haben Linz (`AT003100`), Graz (`AT008100`), Klagenfurt (`AT007100`),
Innsbruck (`AT005100`) und das Kleinwalsertal. Programme lesen die Netzbetreiber-Nummer aus der
Zählpunktnummer (Stellen 3 bis 8) und finden über `netzbetreiber.json` den Netzbereich.

`netzbetreiber.json` ist **nicht amtlich**, sondern aus öffentlichen Listen zusammengeführt (Quelle je
Eintrag). `bestaetigt: true` heißt: in zwei Quellen gleich. Ist eine Nummer nicht enthalten, soll das
Programm den Netzbereich einmal abfragen und sich merken.

## Wie neue Werte hineinkommen

1. Ein **Wächter** (GitHub Actions, täglich) fragt das [RIS](https://ris.bka.gv.at/UI/Ogd.aspx) nach neuen Fassungen der Verordnungen. Er sucht zum einen nach Titeln (neue Verordnungen) und überwacht zum anderen die **geltende Fassung** einzelner Paragrafen (Elektrizitätsabgabegesetz, Erneuerbaren-Ausbau-Gesetz §§ 73–80, Systemnutzungsentgelte-Verordnung). So fallen auch Senkungen oder Aussetzungen auf, die in Sammelgesetzen mit anderem Titel stehen (z. B. Budgetbegleitgesetz). Bekannte Fassungen stehen in `waechter/bekannt.json`. Gibt es eine, entsteht ein Issue (Label `ris`). Solange es offen ist, steht die Verordnung in `index.json` unter `offene_verordnungen`, damit Programme „Neue Verordnung erschienen, Werte noch nicht eingetragen“ anzeigen können.
2. Die Werte werden aus dem amtlichen PDF übertragen und als **Pull Request** eingereicht. `werkzeuge/pruefen.py` prüft Format, Einheiten, Lücken und Überschneidungen und schreibt die geänderten Werte als Kommentar in den Pull Request.
3. Nach dem Merge wird veröffentlicht. **Übernommen wird nirgends automatisch:** Die Programme melden neue Werte, und jede Energiegemeinschaft prüft und übernimmt sie selbst (in eegabrechnung unter Einstellungen › Kostenvergleich mit „Übernehmen“, „Eigene Werte eintragen“ oder „Später“).

Eine Mail-Prüfung gibt es nicht. Wer bei neuen Verordnungen benachrichtigt werden will, beobachtet das Repository („Watch“ › Custom › Issues).

## Lizenz

Die Werte stammen aus amtlichen Verordnungen (frei nach § 7 UrhG). Die Aufbereitung steht unter [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/deed.de); der Code unter MIT. Keine Gewähr – maßgeblich ist immer die kundgemachte Verordnung.
