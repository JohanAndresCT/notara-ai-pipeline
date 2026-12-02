"""Prueba rápida de los endpoints del MVP 3 contra el backend local.

Uso:  .venv\\Scripts\\python demo\\probar_hu_mvp3.py [imagen.png]
Requiere el backend en http://127.0.0.1:8000. Crea (o reutiliza) un usuario demo.
"""
import json
import os
import sys
from pathlib import Path

import requests

# Local by default; for another environment set NOTARA_ORIGIN, NOTARA_EMAIL and NOTARA_PASSWORD.
ORIGIN = os.environ.get("NOTARA_ORIGIN", "http://127.0.0.1:8000").rstrip("/")
BASE = f"{ORIGIN}/api/v1"
EMAIL = os.environ.get("NOTARA_EMAIL", "demo@notara.test")
PASSWORD = os.environ.get("NOTARA_PASSWORD", "DemoNotara2026!")
IMG = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent / "partituras" / "01_estrellita.png"

s = requests.Session()
s.get(f"{BASE}/csrf/")
h = lambda: {"X-CSRFToken": s.cookies.get("csrftoken", ""), "Referer": f"{ORIGIN}/"}

r = s.post(f"{BASE}/auth/register/", json={"name": "Demo", "email": EMAIL, "password": PASSWORD}, headers=h())
if r.status_code >= 400:
    r = s.post(f"{BASE}/auth/login/", json={"email": EMAIL, "password": PASSWORD}, headers=h())
print("login:", r.status_code)


def call(label, path, field):
    with IMG.open("rb") as f:
        r = s.post(f"{BASE}{path}", files={field: (IMG.name, f, "image/png")}, headers=h(), timeout=90)
    try:
        body = json.dumps(r.json(), ensure_ascii=False)[:600]
    except ValueError:
        body = r.text[:300]
    print(f"\n== {label} -> {r.status_code}\n{body}")


call("HU22 recognize-image", "/scores/recognize-image/", "image")
call("HU30/31 omr", "/scores/omr/", "file")
call("HU27/28 recognize-instrument", "/scores/recognize-instrument/", "file")
