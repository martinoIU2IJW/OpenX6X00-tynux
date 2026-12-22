#!/usr/bin/env python3
"""End-to-end test of /api/station: the web server's own app against a running GUI (host/build.sh run) on its socket.
    python3 tools/station_api/station_api_test.py       (needs bottle 0.12)
It changes the callsign and the locator of that GUI."""
import json, os, sys, threading, time, urllib.error, urllib.request
from wsgiref.simple_server import make_server, WSGIRequestHandler
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "webserver", "src"))
try:
    import cgi  # noqa: F401
except ImportError:     # gone in Python 3.13; bottle 0.12, the radio's, imports it, for forms only
    import types
    cgi = types.ModuleType("cgi"); cgi.FieldStorage = object; sys.modules["cgi"] = cgi
import bottle
from x6100_webserver import apps, settings
settings.DB_PATH = "build-host/data/params.db"

class H(WSGIRequestHandler):
    def log_message(self, *a): pass

srv = make_server("127.0.0.1", 0, apps.app, handler_class=H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
URL = "http://127.0.0.1:%d/api/station" % srv.server_port
bad = 0

def call(body=None, headers=None, raw=None):
    d = raw if raw is not None else None if body is None else json.dumps(body).encode()
    r = urllib.request.Request(URL, d, dict({"Content-Type": "application/json"}, **(headers or {})))
    try:
        with urllib.request.urlopen(r, timeout=8) as f: return f.status, json.load(f)
    except urllib.error.HTTPError as e:
        t = e.read().decode()
        try: return e.code, json.loads(t)
        except ValueError: return e.code, {"msg": "(html)"}

def check(what, got, status, **want):
    global bad
    ok = got[0] == status and all(got[1].get(k) == v for k, v in want.items())
    bad += not ok
    print("ok  " if ok else "FAIL", what, "->", got[0], json.dumps(got[1]))

check("read", call(), 200)
check("callsign and position", call({"callsign": "iu1abc", "lat": 45.4642, "lon": 9.19, "acc": 12}), 200, callsign="IU1ABC", qth="JN45ol", src="Phone")
check("read back", call(), 200, callsign="IU1ABC", qth="JN45ol")
check("position alone keeps the callsign", call({"lat": 41.9028, "lon": 12.4964}), 200, callsign="IU1ABC", qth="JN61fv")
check("locator alone", call({"qth": "JN45"}), 200, qth="JN45", callsign="IU1ABC")
check("portable", call({"callsign": "IU1ABC/P"}), 200, callsign="IU1ABC/P")
check("southern, western", call({"lat": -33.45, "lon": -70.66}), 200, qth="FF46qn")
for what, b in {"empty callsign": {"callsign": ""}, "word": {"callsign": "HELLO"}, "symbols": {"callsign": "IU1<b>"},
                "too long": {"callsign": "IU1ABCDEFGHIJ"}, "bad locator": {"qth": "ZZ99"}, "empty locator": {"qth": ""},
                "lat only": {"lat": 45}, "lat 91": {"lat": 91, "lon": 9}, "coarse": {"lat": 45, "lon": 9, "acc": 5000},
                "negative acc": {"lat": 45, "lon": 9, "acc": -1}, "text lat": {"lat": "45", "lon": 9},
                "both": {"qth": "JN45", "lat": 45, "lon": 9}, "unknown key": {"freq": 1}, "nothing": {}, "list": [1],
                "good callsign, bad position": {"callsign": "IK1XYZ", "lat": 95, "lon": 9}}.items():
    check("refused: " + what, call(b), 400)
check("refused: NaN", call(raw=b'{"lat": NaN, "lon": 9}'), 400)
check("refused: no JSON", call(raw=b"hello"), 400)
check("refused: another web site", call({"callsign": "IK1XYZ"}, {"Origin": "https://evil.example"}), 403)
check("nothing changed by the refused", call(), 200, callsign="IU1ABC/P", qth="FF46qn")
check("last", call({"callsign": "IU1ABC", "lat": 45.4642, "lon": 9.19, "acc": 8}), 200, callsign="IU1ABC", qth="JN45ol")
print("FAILED: %d" % bad if bad else "all passed"); sys.exit(bool(bad))
