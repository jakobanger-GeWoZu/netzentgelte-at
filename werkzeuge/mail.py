#!/usr/bin/env python3
"""Schickt eine Mail an die prüfende Person (PRUEFER_EMAIL).

  python3 werkzeuge/mail.py "Betreff" datei-mit-text.md

Zugang aus der Umgebung: SMTP_HOST, SMTP_PORT (Standard 587, 465 = SSL), SMTP_USER, SMTP_PASSWORD, SMTP_FROM.
Fehlt etwas davon, wird nichts gesendet (kein Fehler) – dann bleibt nur die GitHub-Benachrichtigung.
"""
import os
import smtplib
import sys
from email.message import EmailMessage


def main():
    betreff, datei = sys.argv[1], sys.argv[2]
    an = os.environ.get("PRUEFER_EMAIL", "").strip()
    host = os.environ.get("SMTP_HOST", "").strip()
    von = os.environ.get("SMTP_FROM", "").strip()
    if not (an and host and von):
        print("Mail übersprungen: PRUEFER_EMAIL, SMTP_HOST oder SMTP_FROM nicht gesetzt.")
        return
    port = int(os.environ.get("SMTP_PORT") or 587)
    m = EmailMessage()
    m["Subject"], m["From"], m["To"] = betreff, von, an
    m.set_content(open(datei, encoding="utf-8").read())
    user, pw = os.environ.get("SMTP_USER", ""), os.environ.get("SMTP_PASSWORD", "")
    if port == 465:
        s = smtplib.SMTP_SSL(host, port, timeout=30)
    else:
        s = smtplib.SMTP(host, port, timeout=30)
        s.starttls()
    with s:
        if user:
            s.login(user, pw)
        s.send_message(m)
    print(f"Mail an die prüfende Person gesendet: {betreff}")


if __name__ == "__main__":
    main()
