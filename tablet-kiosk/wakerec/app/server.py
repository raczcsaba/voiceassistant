"""Wake word recording page for the kiosk tablet (LAN only, self-signed HTTPS so Chrome allows the mic).

GET /          the page (www/index.html)
GET /status    {"done": ["r1/005_pos.wav", ...]}
POST /upload?round=1&idx=5&kind=pos&text=...   body = 16 kHz mono WAV -> /data/r1/005_pos.wav (+ index.tsv)
"""
import http.server
import json
import os
import ssl
import time
import urllib.parse

ROOT = os.path.dirname(os.path.abspath(__file__))
DATA = os.environ.get("DATA", "/data")


class H(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=os.path.join(ROOT, "www"), **k)

    def _json(self, obj, code=200):
        b = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(b)

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def do_GET(self):
        if self.path.startswith("/status"):
            done = sorted(os.path.relpath(os.path.join(dp, f), DATA)
                          for dp, _, fs in os.walk(DATA) for f in fs if f.endswith(".wav"))
            return self._json({"done": done})
        return super().do_GET()

    def do_POST(self):
        try:
            u = urllib.parse.urlparse(self.path)
            q = urllib.parse.parse_qs(u.query)
            rnd, idx, kind, text = int(q["round"][0]), int(q["idx"][0]), q["kind"][0], q["text"][0]
            n = int(self.headers["Content-Length"])
            if u.path != "/upload" or kind not in ("pos", "hey", "neg") or not 0 < rnd < 10 \
                    or not 0 <= idx < 1000 or not 44 < n < 8_000_000:
                return self._json({"ok": False, "error": "bad request"}, 400)
            body = self.rfile.read(n)
            if body[:4] != b"RIFF":
                return self._json({"ok": False, "error": "not wav"}, 400)
            d = os.path.join(DATA, f"r{rnd}")
            os.makedirs(d, exist_ok=True)
            name = f"{idx:03d}_{kind}.wav"
            with open(os.path.join(d, name), "wb") as f:
                f.write(body)
            with open(os.path.join(d, "index.tsv"), "a", encoding="utf-8") as f:
                f.write(f"{name}\t{text}\t{kind}\t{time.strftime('%F %T')}\n")
            return self._json({"ok": True, "name": f"r{rnd}/{name}"})
        except Exception as e:  # keep serving
            return self._json({"ok": False, "error": str(e)}, 500)


srv = http.server.ThreadingHTTPServer(("0.0.0.0", 8445), H)
ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
ctx.load_cert_chain("/certs/cert.pem", "/certs/key.pem")
srv.socket = ctx.wrap_socket(srv.socket, server_side=True)
print("wakerec on :8445", flush=True)
srv.serve_forever()
