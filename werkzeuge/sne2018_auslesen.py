#!/usr/bin/env python3
"""Hilfswerkzeug: liest Netznutzungsentgelt (§ 5 Abs. 1), EEG-Reduktion (§ 5 Abs. 1a) und
Netzverlustentgelt (§ 6) aus der konsolidierten Fassung der SNE-V 2018 im RIS und gibt
einen Vorschlag im Format von daten/v1 aus. Ein Mensch vergleicht danach jede Zahl mit RIS.

    python3 werkzeuge/sne2018_auslesen.py --p5 NOR40273638 --p6 NOR40273639 \
        --gueltig-ab 2026-01-01 > vorschlag.json

Nur Standardbibliothek. Die Dokumentnummern (NOR…) stehen im RIS bei der jeweiligen Fassung.
In der SNE-V 2018 sind Leistungspreise je kW und JAHR angegeben (anders als ab SNT-V 2027).
"""
import argparse
import html
import json
import re
import sys
import urllib.request

BEREICHE = {
    "Burgenland": "burgenland", "Kärnten": "kaernten", "Klagenfurt": "klagenfurt",
    "Niederösterreich": "niederoesterreich", "Oberösterreich": "oberoesterreich", "Linz": "linz",
    "Salzburg": "salzburg", "Steiermark": "steiermark", "Graz": "graz", "Tirol": "tirol",
    "Innsbruck": "innsbruck", "Vorarlberg": "vorarlberg", "Wien": "wien", "Kleinwalsertal": "kleinwalsertal",
    "Österreich": "oesterreich",
}
MESSART = {
    "gemessene Leistung": ("leistungsgemessen", ""),
    "nicht gemessene Leist.": ("nicht_leistungsgemessen", ""),
    "nicht gemessene Leist., Doppeltarif": ("nicht_leistungsgemessen", "doppeltarif"),
    "unterbrechbar": ("unterbrechbar", ""),
}
TITEL = "Systemnutzungsentgelte-Verordnung 2018 (SNE-V 2018), BGBl. II Nr. 398/2017 idF BGBl. II Nr. 305/2025"
BGBL = "BGBl. II Nr. 398/2017 idF BGBl. II Nr. 305/2025"


def ris_text(nor):
    url = f"https://ogd.ris.bka.gv.at/Dokumente/Bundesnormen/{nor}/{nor}.html"
    t = urllib.request.urlopen(url, timeout=60).read().decode("utf-8", "replace")
    t = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", t, flags=re.S)
    t = html.unescape(re.sub(r"<[^>]+>", " ", t)).replace("|", " ")
    t = re.sub(r"\s+", " ", t)
    # Vorlesehilfen des RIS ("Ziffer 2", "Litera a", "Absatz eins a,") entfernen
    t = re.sub(r" (?:Ziffer|Litera|Sub-Litera) [0-9a-z]+(?:,)? ", " ", t)
    return t, url


def zahl(s):
    return float(s.replace(" ", "").replace(",", "."))


def netznutzung(t, url, ab):
    abs1 = t[t.index("(1) Absatz eins"):t.index("Netznutzungsentgelt für Regelreserve")]
    out = []
    for m in re.finditer(r"(\d)\. Netznutzungsentgelt für die Netzebene (\d):(.*?)(?=\d\. Netznutzungsentgelt|$)", abs1):
        ebene = int(m.group(2))
        for b in re.finditer(r"[a-n]\) Bereich ([A-Za-zÄÖÜäöüß]+): (.*?)(?= [a-n]\) Bereich |$)", m.group(3)):
            bereich, rest = BEREICHE[b.group(1)], b.group(2)
            rest = re.sub(r"\(Anm\.:.*?\)\s*Anmerkung.*?\)", "", rest)
            teile = re.split(r" ?([a-d]{2})\) ", " " + rest)
            zeilen = [("", teile[0].strip())] if teile[0].strip() else []
            zeilen += [(teile[i], teile[i + 1].strip()) for i in range(1, len(teile), 2)]
            for _, z in zeilen:
                name = "gemessene Leistung"
                for k in sorted(MESSART, key=len, reverse=True):
                    if z.startswith(k):
                        name, z = k, z[len(k):].strip()
                        break
                messart, variante = MESSART[name]
                e = {"netzbereich": bereich, "netzebene": ebene, "messart": messart}
                if variante:
                    e["variante"] = variante
                pm = re.match(r"(\d{1,3}(?: \d{3})*) /Jahr (.*)", z)
                if pm:
                    e["pauschale_eur_jahr"] = round(zahl(pm.group(1)) / 100, 2)
                    z = pm.group(2)
                lm = re.match(r"(\d{1,3}(?: \d{3})*) (\d+,\d+.*)", z)
                if lm:
                    e["leistungspreis_ct_kw"] = zahl(lm.group(1))
                    e["leistungspreis_zeitraum"] = "jahr"
                    z = lm.group(2)
                aps = [zahl(x) for x in re.findall(r"\d+,\d+", z)]
                e["arbeitspreis_ct_kwh"] = aps[0]
                if len(aps) > 1:
                    if variante == "doppeltarif":
                        e["anmerkung"] = f"Doppeltarif: Arbeitspreis Tag {aps[0]:.2f} ct/kWh (hier eingetragen), Nacht {aps[1]:.2f} ct/kWh."
                    else:
                        e["arbeitspreis_snap_winap_ct_kwh"] = aps[1]
                stelle = f"§ 5 Abs. 1 Z {m.group(1)}"
                e.update({"gueltig_ab": ab, "gueltig_bis": None, "status": "in_kraft",
                          "quelle": {"titel": TITEL, "fundstelle": stelle, "url": url, "bgbl": BGBL}})
                out.append(e)
    return out


def reduktionen(t, url, ab):
    a = t[t.index("(1a)"):]
    out = []
    for gem, nes, rx, stelle in [
        ("lokal", [6, 7], r"im Lokalbereich für die Netzebenen 6 und 7 um (\d+) %", "§ 5 Abs. 1a Z 1"),
        ("regional", [6, 7], r"im Regionalbereich .*?für die Netzebenen 6 und 7 um (\d+) %", "§ 5 Abs. 1a Z 2 lit. a"),
        ("regional", [4, 5], r"für die Netzebenen 4 und 5 um (\d+) %", "§ 5 Abs. 1a Z 2 lit. b"),
    ]:
        out.append({"gemeinschaft": gem, "netzebenen": nes, "reduktion_pct": int(re.search(rx, a).group(1)),
                    "gilt_fuer": ["netznutzung_arbeitspreis"], "gueltig_ab": ab, "gueltig_bis": None, "status": "in_kraft",
                    "quelle": {"titel": TITEL, "fundstelle": stelle, "url": url, "bgbl": BGBL}})
    return out


def netzverlust(t):
    m = re.search(r"Netzbereich NE 1 NE 2 NE 3 NE 4 NE 5 NE 6 NE 7 (.*?) \* in NE 3", t)
    werte = {}
    for z in re.finditer(r"\d+\. ([A-Za-zÄÖÜäöüß]+): ((?:[\d,]+|-|\*)(?: (?:[\d,]+|-|\*)){6})", m.group(1)):
        for ebene, w in enumerate(z.group(2).split(), start=1):
            if w not in ("-", "*"):
                werte[(BEREICHE[z.group(1)], ebene)] = zahl(w)
    return werte


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--p5", required=True)
    ap.add_argument("--p6", required=True)
    ap.add_argument("--gueltig-ab", required=True)
    a = ap.parse_args()
    t5, u5 = ris_text(a.p5)
    t6, _ = ris_text(a.p6)
    nn = netznutzung(t5, u5, a.gueltig_ab)
    nv = netzverlust(t6)
    for e in nn:
        k = (e["netzbereich"], e["netzebene"])
        if k in nv:
            e["netzverlust_ct_kwh"] = nv[k]
            e["quelle"]["fundstelle"] += " und § 6 lit. b (Netzverlust)"
    json.dump({"netzentgelte": nn, "eeg_reduktionen": reduktionen(t5, u5, a.gueltig_ab)}, sys.stdout,
              ensure_ascii=False, indent=1)
    print(f"\n# {len(nn)} Netzentgelte, {len(nv)} Netzverlustwerte", file=sys.stderr)


if __name__ == "__main__":
    main()
