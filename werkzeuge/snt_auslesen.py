"""Hilfswerkzeug: liest die Netznutzungs- und Netzverlustentgelte aus dem Text einer
Systemnutzungsentgelte-Tarife-Verordnung (SNT-V) und schreibt einen Vorschlag als JSON.

Das Ergebnis ist ein VORSCHLAG. Ein Mensch vergleicht jede Zahl mit dem PDF der
Verordnung, bevor sie in daten/v1/netzentgelte.json übernommen wird.

Aufruf:
    pdftotext -raw -enc UTF-8 verordnung.pdf verordnung.txt
    python werkzeuge/snt_auslesen.py verordnung.txt --gueltig-ab 2027-01-01 --quelle snt-v-2027 > vorschlag.json

Getestet am Begutachtungsentwurf der SNT-V 2027 (Textstand Oktober 2026).
"""

from __future__ import annotations

import argparse
import json
import re
import sys

BEREICHE = {
    "Burgenland": "burgenland",
    "Kärnten": "kaernten",
    "Klagenfurt": "klagenfurt",
    "Niederösterreich": "niederoesterreich",
    "Oberösterreich": "oberoesterreich",
    "Linz": "linz",
    "Salzburg": "salzburg",
    "Steiermark": "steiermark",
    "Graz": "graz",
    "Tirol": "tirol",
    "Innsbruck": "innsbruck",
    "Vorarlberg": "vorarlberg",
    "Wien": "wien",
    "Kleinwalsertal": "kleinwalsertal",
}

VARIANTEN = {
    "gemessene Leistung (< 10kW)": "gemessen_bis_10kw",
    "gemessene Leistung (> 10kW)": "gemessen_ueber_10kw",
    "gemessene Leistung": "gemessen",
    "nicht gemessene Leist.": "nicht_gemessen",
    "unterbrechbar": "unterbrechbar",
}

ZAHL = r"(\d[\d ]*(?:,\d+)?)"


def zahl(s: str | None) -> float | None:
    if s is None:
        return None
    return float(s.replace(" ", "").replace(",", "."))


def abschnitt(text: str, start: str, ende: str) -> str:
    i = text.index(start)
    j = text.index(ende, i + len(start))
    return text[i:j]


def zeilen_normalisieren(block: str) -> list[str]:
    # Seitenzahlen entfernen, "d)\nBereich\nNiederösterreich:" zusammenziehen
    block = re.sub(r"\n\d+ von \d+\n", "\n", block)
    block = re.sub(r"([a-n]\))\s*\n\s*Bereich\s*\n\s*", r"\1 Bereich ", block)
    return [z.strip() for z in block.splitlines() if z.strip()]


def netznutzung(block: str, ebene: int, regel: str, gueltig_ab: str, quelle: str) -> list[dict]:
    out: list[dict] = []
    bereich = None
    for z in zeilen_normalisieren(block):
        m = re.match(r"^[a-n]\) Bereich ([A-Za-zÄÖÜäöüß]+):\s*(.*)$", z)
        if m:
            bereich = BEREICHE.get(m.group(1))
            rest = m.group(2)
            if rest:  # Zeile mit Werten direkt beim Bereich (keine Unterteilung)
                w = re.match(rf"^{ZAHL}\s+{ZAHL}$", rest)
                if w and bereich:
                    out.append(eintrag(bereich, ebene, "standard", zahl(w.group(1)), zahl(w.group(2)), None, None, regel, gueltig_ab, quelle))
            continue
        m = re.match(r"^[a-c]{2}\) (.+?)\s+((?:\d[\d ]*(?:,\d+)?|/Jahr|\s)+)$", z)
        if m and bereich:
            name, werte = m.group(1).strip(), m.group(2)
            variante = VARIANTEN.get(name)
            if variante is None:
                raise ValueError(f"Unbekannte Variante: {name!r}")
            pauschale = None
            pm = re.search(rf"{ZAHL}\s*/Jahr", werte)
            if pm:
                pauschale = zahl(pm.group(1))
                werte = werte[pm.end():]
            nums =[zahl(x) for x in re.findall(r"(?:\d{1,3}(?: \d{3})+|\d+)(?:,\d+)?", werte.strip())]
            lp = ap = nap = None
            if variante == "unterbrechbar" or (variante == "nicht_gemessen"):
                if ebene == 7:
                    ap, nap = nums[0], nums[1]
                else:
                    ap = nums[0]
            elif ebene == 7:
                lp, ap, nap = nums
            else:
                lp, ap = nums
            out.append(eintrag(bereich, ebene, variante, lp, ap, nap, pauschale, regel, gueltig_ab, quelle))
    return out


def eintrag(bereich, ebene, variante, lp, ap, nap, pauschale_ct, regel, gueltig_ab, quelle):
    e = {
        "netzbereich": bereich,
        "netzebene": ebene,
        "variante": variante,
        "leistungspreis_ct_kw_monat": lp,
        "arbeitspreis_ct_kwh": ap,
        "nieder_arbeitspreis_ct_kwh": nap,
        "pauschale_eur_jahr": round(pauschale_ct / 100, 2) if pauschale_ct is not None else None,
        "gueltig_ab": gueltig_ab,
        "gueltig_bis": None,
        "quelle": quelle,
        "fundstelle": regel,
    }
    return e


def netzverlust(block: str, gueltig_ab: str, quelle: str) -> list[dict]:
    out = []
    m = re.search(r"Einspeiser \(unabhängig von Netzebene und Netzbereich\)[ .]*" + ZAHL, block)
    if m:
        out.append({"rolle": "einspeiser", "netzbereich": None, "netzebene": None, "ct_kwh": zahl(m.group(1)),
                    "gueltig_ab": gueltig_ab, "gueltig_bis": None, "quelle": quelle, "fundstelle": "§ 11 lit. a"})
    for z in zeilen_normalisieren(block):
        m = re.match(r"^\d+\. ([A-Za-zÄÖÜäöüß]+): ((?:[\d,]+|-)(?: (?:[\d,]+|-)){6})$", z)
        if not m:
            continue
        name = m.group(1)
        bereich = "oesterreich" if name == "Österreich" else BEREICHE[name]
        for ebene, w in enumerate(m.group(2).split(), start=1):
            if w == "-":
                continue
            out.append({"rolle": "entnehmer", "netzbereich": bereich, "netzebene": ebene, "ct_kwh": zahl(w),
                        "gueltig_ab": gueltig_ab, "gueltig_bis": None, "quelle": quelle, "fundstelle": "§ 11 lit. b"})
    return out


def eeg_reduktion(block: str, gueltig_ab: str, quelle: str) -> list[dict]:
    out = []
    def add(bereich, ebenen, pct, stelle):
        out.append({"bereich": bereich, "netzebenen": ebenen, "reduktion_prozent": pct,
                    "gilt_fuer": "netznutzung_arbeitspreis", "rundung": "reduzierter Arbeitspreis in ct/kWh, kaufmännisch auf 2 Kommastellen",
                    "gueltig_ab": gueltig_ab, "gueltig_bis": None, "quelle": quelle, "fundstelle": stelle})
    m = re.search(r"im Lokalbereich für die Netzebenen 6 und 7 um (\d+) %", block)
    add("lokal", [6, 7], int(m.group(1)), "§ 9 Z 1")
    m = re.search(r"für die Netzebenen 6 und 7 um (\d+) %,\s*b\) für die Netzebenen 4 und 5 um (\d+) %", block)
    add("regional", [6, 7], int(m.group(1)), "§ 9 Z 2 lit. a")
    add("regional", [4, 5], int(m.group(2)), "§ 9 Z 2 lit. b")
    m = re.search(r"im Standortbereich um (\d+) ?%", block)
    add("standort", [1, 2, 3, 4, 5, 6, 7], int(m.group(1)), "§ 9 Z 3")
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("textdatei")
    ap.add_argument("--gueltig-ab", required=True)
    ap.add_argument("--quelle", required=True)
    a = ap.parse_args()
    t = open(a.textdatei, encoding="utf-8").read()
    p5 = abschnitt(t, "§ 5. (1)", "Netznutzungsentgelt für Flexibilitätsleistung")
    abs1, abs2 = p5.split("(2) Abweichend von Abs. 1", 1)
    nn: list[dict] = []
    teile = re.split(r"\n(\d)\. Netznutzungsentgelt für die Netzebene (\d):", abs1)
    for k in range(1, len(teile), 3):
        ebene = int(teile[k + 1])
        nn += netznutzung(teile[k + 2], ebene, "§ 5 Abs. 1 Z %s" % teile[k], a.gueltig_ab, a.quelle)
    nn += netznutzung(abs2.split("Netzebene 7:", 1)[1], 7, "§ 5 Abs. 2 (Übergang bis zum neuen Verrechnungssystem)", a.gueltig_ab, a.quelle)
    nv = netzverlust(abschnitt(t, "§ 11.", "Netzanschlussentgelt"), a.gueltig_ab, a.quelle)
    red = eeg_reduktion(abschnitt(t, "§ 9.", "Netznutzungsentgelt für flexible Entnahme"), a.gueltig_ab, a.quelle)
    json.dump({"netznutzung": nn, "netzverlust": nv, "eeg_reduktion": red}, sys.stdout, ensure_ascii=False, indent=1)
    print(f"\n# netznutzung {len(nn)}, netzverlust {len(nv)}, eeg_reduktion {len(red)}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
