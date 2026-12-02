#!/usr/bin/env python3
"""Baut den veröffentlichten Stand nach _site/: Daten unter v1/ plus v1/index.json mit Version und Stand."""
import datetime as dt
import hashlib
import json
import re
import shutil
import subprocess
from pathlib import Path

WURZEL = Path(__file__).resolve().parent.parent
ZIEL = WURZEL / "_site"
DATEIEN = ["netzentgelte.json", "eeg-reduktionen.json", "abgaben.json", "netzbetreiber.json"]


def git(*a):
    return subprocess.run(["git", *a], cwd=WURZEL, capture_output=True, text=True).stdout.strip()


def offene_verordnungen():
    """Offene Wächter-Issues (Label ris): Verordnung erschienen, Werte noch nicht eingetragen."""
    try:
        roh = subprocess.run(["gh", "issue", "list", "--label", "ris", "--state", "open", "--limit", "50",
                              "--json", "title,body,url"], cwd=WURZEL, capture_output=True, text=True, check=True).stdout
    except Exception:  # noqa: BLE001 – ohne gh (lokal) einfach leer
        return []
    out = []
    for i in json.loads(roh or "[]"):
        felder = dict(re.findall(r"^- (Titel|Fundstelle|Ausgegeben|Dokument): (.*)$", i.get("body", ""), re.M))
        out.append({"bgbl": felder.get("Fundstelle", ""), "titel": felder.get("Titel", i["title"]),
                    "datum": felder.get("Ausgegeben", ""), "url": felder.get("Dokument") or i["url"], "issue": i["url"]})
    return sorted(out, key=lambda v: v["datum"])


def main():
    shutil.rmtree(ZIEL, ignore_errors=True)
    (ZIEL / "v1").mkdir(parents=True)
    quellen, inhalt = {}, hashlib.sha256()
    for name in DATEIEN:
        roh = (WURZEL / "daten" / "v1" / name).read_bytes()
        inhalt.update(roh)
        (ZIEL / "v1" / name).write_bytes(roh)
        for e in json.loads(roh)["eintraege"]:
            q = e.get("quelle", {})
            quellen[q.get("url")] = {"titel": q.get("titel"), "bgbl": q.get("bgbl"), "url": q.get("url")}
    stand = json.loads((WURZEL / "daten" / "stand.json").read_text(encoding="utf-8"))
    letzte = git("log", "-1", "--format=%cI", "--", "daten")
    index = {
        "schema": "netzentgelte-at/index/v1",
        "version": inhalt.hexdigest()[:12],
        "letzte_aenderung": letzte or None,
        "zuletzt_geprueft": stand.get("zuletzt_geprueft"),
        "geprueft_von": stand.get("geprueft_von", ""),
        "erzeugt": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "commit": git("rev-parse", "--short", "HEAD"),
        "dateien": {n.removesuffix(".json"): f"v1/{n}" for n in DATEIEN},
        "quellen": sorted(quellen.values(), key=lambda q: q["url"] or ""),
        "offene_verordnungen": offene_verordnungen(),
        "hinweis": "Keine Gewähr; maßgeblich ist die kundgemachte Verordnung. Entwürfe nur zur Vorschau. Jede EEG prüft und übernimmt die Werte selbst.",
        "lizenz": "CC BY 4.0, Werte aus amtlichen Verordnungen",
    }
    (ZIEL / "v1" / "index.json").write_text(json.dumps(index, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (ZIEL / "index.html").write_text(
        "<!doctype html><meta charset=utf-8><title>Netzentgelte Österreich</title>"
        "<h1>Netzentgelte Österreich</h1><p>Daten: <a href=v1/index.json>v1/index.json</a> · "
        "<a href=https://github.com/jakobanger-GeWoZu/netzentgelte-at>Quelle und Anleitung</a></p>\n", encoding="utf-8")
    print(f"_site gebaut, Version {index['version']}")


if __name__ == "__main__":
    main()
