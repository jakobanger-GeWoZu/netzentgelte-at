#!/usr/bin/env python3
"""Prüft die Daten unter daten/v1 (Format, Einheiten, Lücken, Überschneidungen).

  python3 werkzeuge/pruefen.py                 # nur prüfen, Exit-Code 1 bei Fehlern
  python3 werkzeuge/pruefen.py --diff BASIS    # zusätzlich Änderungen gegen eine Git-Referenz als Markdown

Nur Standardbibliothek, damit es überall ohne Installation läuft.
"""
import datetime as dt
import json
import re
import subprocess
import sys
from pathlib import Path

WURZEL = Path(__file__).resolve().parent.parent
DATEN = WURZEL / "daten" / "v1"

NETZBEREICHE = {
    "burgenland", "kaernten", "klagenfurt", "niederoesterreich", "oberoesterreich", "linz", "salzburg",
    "steiermark", "graz", "tirol", "innsbruck", "vorarlberg", "wien", "kleinwalsertal", "oesterreich",
}
MESSARTEN = {
    "nicht_leistungsgemessen", "leistungsgemessen", "leistungsgemessen_bis_10kw", "leistungsgemessen_ueber_10kw",
    "unterbrechbar",
}
STATUS = {"in_kraft", "entwurf"}
# Feld → (min, max) plausibler Bereich
WERTE = {
    "arbeitspreis_ct_kwh": (0, 50),
    "arbeitspreis_snap_winap_ct_kwh": (0, 50),
    "leistungspreis_ct_kw": (0, 100000),
    "pauschale_eur_jahr": (0, 2000),
    "netzverlust_ct_kwh": (0, 5),
}
GEMEINSCHAFTEN = {"lokal", "regional", "standort", "beg"}
ABGABEN = {"elektrizitaetsabgabe", "foerderbeitrag_arbeit", "foerderbeitrag_leistung", "foerderbeitrag_netzverlust",
           "foerderpauschale"}

fehler: list[str] = []


def f(ort, text):
    fehler.append(f"{ort}: {text}")


def datum(ort, s, leer_ok=False):
    if s is None and leer_ok:
        return None
    try:
        return dt.date.fromisoformat(s)
    except (TypeError, ValueError):
        f(ort, f"Datum ungültig: {s!r} (JJJJ-MM-TT)")
        return None


def gemeinsam(ort, e):
    for k in ("id", "gueltig_ab", "status", "quelle"):
        if k not in e:
            f(ort, f"Feld {k} fehlt")
    if e.get("status") not in STATUS:
        f(ort, f"status muss {sorted(STATUS)} sein")
    ab = datum(ort, e.get("gueltig_ab"))
    bis = datum(ort, e.get("gueltig_bis"), leer_ok=True)
    if ab and bis and bis < ab:
        f(ort, "gueltig_bis liegt vor gueltig_ab")
    qu = e.get("quelle") or {}
    if not qu.get("titel") or not qu.get("fundstelle"):
        f(ort, "quelle braucht titel und fundstelle")
    if not str(qu.get("url", "")).startswith("https://"):
        f(ort, "quelle.url muss mit https:// beginnen")
    if e.get("status") == "in_kraft" and not qu.get("bgbl"):
        f(ort, "in Kraft stehende Werte brauchen quelle.bgbl (z. B. BGBl. II Nr. 123/2026)")
    return ab, bis


def ueberschneidungen(datei, eintraege, schluessel):
    gruppen: dict = {}
    for e in eintraege:
        for s in schluessel(e):
            gruppen.setdefault(s, []).append(e)
    for s, es in gruppen.items():
        es = sorted(es, key=lambda e: e.get("gueltig_ab") or "")
        for a, b in zip(es, es[1:]):
            a_bis = a.get("gueltig_bis")
            if a_bis is None or a_bis >= b.get("gueltig_ab", ""):
                f(f"{datei} {a.get('id')} / {b.get('id')}", f"Zeiträume überschneiden sich für {s} "
                  "(beim älteren Eintrag gueltig_bis setzen)")


def lade(name):
    p = DATEN / name
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
    except Exception as ex:  # noqa: BLE001
        f(name, f"kein gültiges JSON: {ex}")
        return []
    if not isinstance(d.get("eintraege"), list):
        f(name, "eintraege muss eine Liste sein")
        return []
    ids = [e.get("id") for e in d["eintraege"]]
    for i in {i for i in ids if ids.count(i) > 1}:
        f(name, f"id doppelt: {i}")
    return d["eintraege"]


def pruefe_netzentgelte(es):
    for e in es:
        ort = f"netzentgelte.json {e.get('id')}"
        gemeinsam(ort, e)
        if e.get("netzbereich") not in NETZBEREICHE:
            f(ort, f"netzbereich unbekannt: {e.get('netzbereich')!r}")
        if e.get("netzebene") not in range(1, 8):
            f(ort, "netzebene muss 1 bis 7 sein")
        if e.get("messart") not in MESSARTEN:
            f(ort, f"messart muss {sorted(MESSARTEN)} sein")
        hat = False
        for k, (lo, hi) in WERTE.items():
            v = e.get(k)
            if v is None:
                continue
            hat = True
            if not isinstance(v, (int, float)) or isinstance(v, bool) or not lo <= v <= hi:
                f(ort, f"{k}={v!r} außerhalb {lo}…{hi}")
        if not hat:
            f(ort, "kein Wert eingetragen")
        if "leistungspreis_ct_kw" in e and e.get("leistungspreis_zeitraum") not in ("monat", "jahr", "unklar"):
            f(ort, "leistungspreis_zeitraum muss monat, jahr oder unklar sein")
        unbekannt = set(e) - set(WERTE) - {"id", "netzbereich", "netzebene", "messart", "variante", "gueltig_ab",
                                           "gueltig_bis", "status", "quelle", "anmerkung", "leistungspreis_zeitraum"}
        if unbekannt:
            f(ort, f"unbekannte Felder: {sorted(unbekannt)}")
    ueberschneidungen("netzentgelte.json", es, lambda e: [(e.get("netzbereich"), e.get("netzebene"), e.get("messart"),
                                                          e.get("variante", ""), e.get("status"))])


def pruefe_reduktionen(es):
    for e in es:
        ort = f"eeg-reduktionen.json {e.get('id')}"
        gemeinsam(ort, e)
        if e.get("gemeinschaft") not in GEMEINSCHAFTEN:
            f(ort, f"gemeinschaft muss {sorted(GEMEINSCHAFTEN)} sein")
        nes = e.get("netzebenen")
        if not isinstance(nes, list) or not nes or any(n not in range(1, 8) for n in nes):
            f(ort, "netzebenen muss eine Liste aus 1 bis 7 sein")
        v = e.get("reduktion_pct")
        if not isinstance(v, (int, float)) or not 0 <= v <= 100:
            f(ort, "reduktion_pct muss 0 bis 100 sein")
        if not e.get("gilt_fuer"):
            f(ort, "gilt_fuer fehlt (z. B. [\"netznutzung_arbeitspreis\"])")
    ueberschneidungen("eeg-reduktionen.json", es,
                      lambda e: [(e.get("gemeinschaft"), n, e.get("status")) for n in (e.get("netzebenen") or [])])


def pruefe_abgaben(es):
    for e in es:
        ort = f"abgaben.json {e.get('id')}"
        gemeinsam(ort, e)
        if e.get("art") not in ABGABEN:
            f(ort, f"art muss {sorted(ABGABEN)} sein")
        if not isinstance(e.get("wert"), (int, float)) or e.get("wert") < 0:
            f(ort, "wert fehlt oder ist negativ")
        if e.get("messart") is not None and e.get("messart") not in MESSARTEN:
            f(ort, f"messart muss {sorted(MESSARTEN)} sein")
        if not e.get("einheit"):
            f(ort, "einheit fehlt (z. B. ct_kwh, eur_jahr)")
    ueberschneidungen("abgaben.json", es, lambda e: [(e.get("art"), e.get("netzebene"), e.get("messart", ""),
                                                     e.get("variante", ""), e.get("status"))])


def pruefe_netzbetreiber(es):
    for e in es:
        ort = f"netzbetreiber.json {e.get('id')}"
        if not re.fullmatch(r"AT\d{6}", str(e.get("nummer", ""))) or e.get("id") != e.get("nummer"):
            f(ort, "nummer muss AT + 6 Ziffern sein und gleich id")
        if e.get("netzbereich") not in NETZBEREICHE:
            f(ort, f"netzbereich unbekannt: {e.get('netzbereich')!r}")
        if not e.get("name"):
            f(ort, "name fehlt")
        if not str((e.get("quelle") or {}).get("url", "")).startswith("https://"):
            f(ort, "quelle.url muss mit https:// beginnen")


def diff_markdown(basis):
    """Markdown-Tabelle der geänderten Einträge gegen eine Git-Referenz (für Mail und PR-Kommentar)."""
    zeilen = []
    for name in ("netzentgelte.json", "eeg-reduktionen.json", "abgaben.json", "netzbetreiber.json"):
        try:
            alt = json.loads(subprocess.run(["git", "show", f"{basis}:daten/v1/{name}"], cwd=WURZEL,
                                            capture_output=True, text=True, check=True).stdout)["eintraege"]
        except Exception:  # noqa: BLE001
            alt = []
        neu = json.loads((DATEN / name).read_text(encoding="utf-8"))["eintraege"]
        a, n = {e["id"]: e for e in alt}, {e["id"]: e for e in neu}
        for i in sorted(set(a) | set(n)):
            if a.get(i) == n.get(i):
                continue
            art = "neu" if i not in a else ("entfernt" if i not in n else "geändert")
            e = n.get(i) or a[i]
            werte = {k: v for k, v in e.items() if k not in ("id", "quelle", "anmerkung")}
            vorher = ""
            if art == "geändert":
                vorher = ", ".join(f"{k}: {a[i].get(k)!r} → {n[i].get(k)!r}" for k in sorted(set(a[i]) | set(n[i]))
                                   if a[i].get(k) != n[i].get(k) and k != "quelle")
            qu = e.get("quelle", {})
            zeilen.append(f"| {name} | `{i}` | {art} | {vorher or json.dumps(werte, ensure_ascii=False)} | "
                          f"[{qu.get('fundstelle', '')}]({qu.get('url', '')}) |")
    if not zeilen:
        return "Keine Änderungen an den Werten."
    return "| Datei | Eintrag | Art | Werte | Quelle |\n|---|---|---|---|---|\n" + "\n".join(zeilen)


def main():
    pruefe_netzentgelte(lade("netzentgelte.json"))
    pruefe_reduktionen(lade("eeg-reduktionen.json"))
    pruefe_abgaben(lade("abgaben.json"))
    pruefe_netzbetreiber(lade("netzbetreiber.json"))
    if "--diff" in sys.argv:
        print(diff_markdown(sys.argv[sys.argv.index("--diff") + 1]))
    if fehler:
        print("\n".join(["FEHLER:"] + fehler), file=sys.stderr)
        sys.exit(1)
    if "--diff" not in sys.argv:
        print("Alle Daten in Ordnung.")


if __name__ == "__main__":
    main()
