#!/usr/bin/env python3
"""Sucht im RIS (Open Government Data, Bundesgesetzblatt authentisch) nach Verordnungen aus
waechter/suchbegriffe.json und gibt die Treffer als JSON-Liste aus:
[{"id", "bgbl", "titel", "datum", "url"}].

Schnittstelle: https://data.bka.gv.at/ris/api/v2.6/Bundesrecht (CC BY 4.0, ohne Schlüssel).
"""
import json
import sys
import urllib.parse
import urllib.request
from pathlib import Path

API = "https://data.bka.gv.at/ris/api/v2.6/Bundesrecht"
CFG = json.loads((Path(__file__).parent / "suchbegriffe.json").read_text(encoding="utf-8"))


def abfrage(titel):
    q = {
        "Applikation": "BgblAuth",
        "Titel": titel,
        "Kundmachungsdatum.Von": CFG.get("ab_datum", "2025-01-01"),
        "DokumenteProSeite": "OneHundred",
    }
    url = API + "?" + urllib.parse.urlencode(q)
    req = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "netzentgelte-at-waechter"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def dokumente(knoten):
    """Alle Dokument-Metadaten im Ergebnis, egal ob Liste oder einzelnes Objekt."""
    if isinstance(knoten, dict):
        if "Metadaten" in knoten:
            yield knoten
        for v in knoten.values():
            yield from dokumente(v)
    elif isinstance(knoten, list):
        for v in knoten:
            yield from dokumente(v)


def text(v):
    if isinstance(v, dict):
        return v.get("#text") or v.get("item") or ""
    if isinstance(v, list):
        return ", ".join(text(x) for x in v)
    return str(v or "")


def geltende_fassungen(eintrag, bekannt):
    """Neue Fassungen einzelner Paragrafen eines Gesetzes bzw. einer Verordnung (RIS, Bundesrecht konsolidiert).
    Findet auch Änderungen, die in Sammelgesetzen mit ganz anderem Titel kundgemacht wurden."""
    seite, gefunden = 1, {}
    while True:
        q = {"Applikation": "BrKons", "Gesetzesnummer": eintrag["gesetzesnummer"],
             "DokumenteProSeite": "OneHundred", "Seitennummer": seite}
        req = urllib.request.Request(API + "?" + urllib.parse.urlencode(q),
                                     headers={"Accept": "application/json", "User-Agent": "netzentgelte-at-waechter"})
        with urllib.request.urlopen(req, timeout=60) as r:
            erg = json.load(r)
        for d in dokumente(erg):
            m = d["Metadaten"]
            br = m.get("Bundesrecht", {})
            ko = br.get("BrKons", {}) if isinstance(br, dict) else {}
            doc_id = text(m.get("Technisch", {}).get("ID"))
            para = text(ko.get("ArtikelParagraphAnlage"))
            ab = text(ko.get("Inkrafttretensdatum"))
            if not doc_id or doc_id in bekannt or ab < CFG.get("ab_datum", "2025-01-01"):
                continue
            if eintrag.get("paragrafen") and para not in eintrag["paragrafen"]:
                continue
            gefunden[doc_id] = {
                "id": doc_id,
                "bgbl": text(ko.get("Kundmachungsorgan")),
                "titel": f"{text(br.get('Kurztitel')) or eintrag['name']} {para}, Fassung ab {ab}",
                "datum": ab,
                "url": f"https://www.ris.bka.gv.at/Dokumente/Bundesnormen/{doc_id}/{doc_id}.html",
                "suchbegriff": f"geltende Fassung {eintrag['name']}",
            }
        treffer_gesamt = int(text(erg["OgdSearchResult"]["OgdDocumentResults"]["Hits"]) or 0)
        if seite * 100 >= treffer_gesamt:
            return gefunden
        seite += 1


def main():
    treffer = {}
    bekannt_datei = Path(__file__).parent / "bekannt.json"
    bekannt = set(json.loads(bekannt_datei.read_text(encoding="utf-8"))["ids"]) if bekannt_datei.exists() else set()
    for eintrag in CFG.get("geltende_fassungen", []):
        try:
            treffer.update(geltende_fassungen(eintrag, bekannt))
        except Exception as ex:  # noqa: BLE001
            print(f"RIS-Abfrage „{eintrag['name']}“ fehlgeschlagen: {ex}", file=sys.stderr)
            sys.exit(2)
    for titel in CFG["titel"]:
        try:
            erg = abfrage(titel)
        except Exception as ex:  # noqa: BLE001
            print(f"RIS-Abfrage „{titel}“ fehlgeschlagen: {ex}", file=sys.stderr)
            sys.exit(2)
        for d in dokumente(erg):
            m = d["Metadaten"]
            tech, br = m.get("Technisch", {}), m.get("Bundesrecht", {})
            bg = br.get("BgblAuth", {}) if isinstance(br, dict) else {}
            doc_id = text(tech.get("ID"))
            if not doc_id:
                continue
            treffer[doc_id] = {
                "id": doc_id,
                "bgbl": text(bg.get("Bgblnummer")),
                "titel": text(br.get("Kurztitel") or br.get("Titel")),
                "datum": text(bg.get("Ausgabedatum")),
                "url": text(m.get("Allgemein", {}).get("DokumentUrl"))
                or f"https://www.ris.bka.gv.at/Dokumente/BgblAuth/{doc_id}/{doc_id}.pdf",
                "suchbegriff": titel,
            }
    print(json.dumps(sorted(treffer.values(), key=lambda t: t["datum"]), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
