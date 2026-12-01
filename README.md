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

Adresse: `https://jakobanger-gewozu.github.io/netzentgelte-at/v1/index.json`

Empfehlung für Programme: einmal täglich `index.json` holen, bei neuer `version` die Dateien laden, lokal speichern und bei einem Ausfall mit dem letzten Stand weiterrechnen.

## Regeln für die Daten

- **Nichts wird überschrieben.** Ändert sich ein Wert – auch mitten im Jahr –, kommt ein neuer Eintrag mit neuem `gueltig_ab` dazu; der alte bekommt `gueltig_bis`. Vergangene Monate werden so immer mit dem damals gültigen Wert gerechnet.
- **Jeder Wert hat eine Quelle**: Bundesgesetzblatt-Nummer, Paragraf/Anlage, Link.
- **`status`**: `in_kraft` (kundgemacht) oder `entwurf` (Begutachtungsentwurf, nur zur Vorschau). Programme sollen `entwurf` nur verwenden, wenn sie das ausdrücklich wollen.
- **Einheiten** stehen im Feldnamen: `_ct_kwh` = Cent je kWh netto, `_eur_kw_jahr` = Euro je kW und Jahr netto, `_eur_jahr` = Euro je Jahr netto, `_pct` = Prozent.
- **Nur amtliche Werte.** Daten aus dem E-Control-Tarifkalkulator (Lieferantenpreise, berechnete Netzkosten) gehören **nicht** hierher – deren Weitergabe ist laut Nutzungsbedingungen nicht erlaubt.

## Wie neue Werte hineinkommen

1. Ein **Wächter** (GitHub Actions, täglich) fragt das [RIS](https://ris.bka.gv.at/UI/Ogd.aspx) nach neuen Fassungen der Verordnungen. Gibt es eine, entsteht ein Issue und eine **Mail an die prüfende Person**.
2. Die Werte werden aus dem amtlichen PDF übertragen und als **Pull Request** eingereicht. `werkzeuge/pruefen.py` prüft Format, Einheiten, Lücken und Überschneidungen.
3. Die prüfende Person bekommt eine **Mail mit allen geänderten Werten** und den Links zur Quelle, vergleicht sie mit der Verordnung und übernimmt den Pull Request (Merge). Erst dann wird veröffentlicht.

Die Mailadresse der prüfenden Person steht in der Repository-Variable `PRUEFER_EMAIL` und kann jederzeit geändert werden (Settings › Secrets and variables › Actions › Variables). Versand über die Secrets `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM`. Ohne diese Angaben gibt es nur das Issue (GitHub schickt dazu ohnehin eine Benachrichtigung).

## Lizenz

Die Werte stammen aus amtlichen Verordnungen (frei nach § 7 UrhG). Die Aufbereitung steht unter [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/deed.de); der Code unter MIT. Keine Gewähr – maßgeblich ist immer die kundgemachte Verordnung.
