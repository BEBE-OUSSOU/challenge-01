"""Tarayıcıdan izlemek için MJPEG yayını. Kartın Minimal imajında ekran olmadığından görüntü
http://<kart-ip>:8080 adresinden izlenir."""
from __future__ import annotations

import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import cv2

SAYFA = b"""<!doctype html><html><head><meta charset="utf-8"><title>Kafa tepesi takibi</title>
<style>body{margin:0;background:#111;color:#eee;font-family:sans-serif;text-align:center}
img{max-width:100%;height:auto}</style></head>
<body><h3>T3 Gemstone O1 &middot; kafa tepesi takibi</h3><img src="/video"></body></html>"""


class _Isleyici(BaseHTTPRequestHandler):
    yayin = None

    def log_message(self, *a):
        pass

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(SAYFA)
            return
        if self.path != "/video":
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=kare")
        self.end_headers()
        son = -1
        try:
            while True:
                jpeg, no = self.yayin.bekle(son)
                if jpeg is None:
                    continue
                son = no
                self.wfile.write(b"--kare\r\nContent-Type: image/jpeg\r\n")
                self.wfile.write(f"Content-Length: {len(jpeg)}\r\n\r\n".encode())
                self.wfile.write(jpeg + b"\r\n")
        except (BrokenPipeError, ConnectionResetError):
            pass


class MjpegYayin:
    def __init__(self, port: int = 8080, kalite: int = 75):
        self.kalite = kalite
        self._jpeg, self._no = None, 0
        self._kosul = threading.Condition()
        _Isleyici.yayin = self
        self.sunucu = ThreadingHTTPServer(("0.0.0.0", port), _Isleyici)
        self.sunucu.daemon_threads = True
        threading.Thread(target=self.sunucu.serve_forever, daemon=True).start()
        print(f"Görüntü yayını: http://<kart-ip>:{port}")

    def koy(self, kare) -> None:
        ok, jpeg = cv2.imencode(".jpg", kare, [cv2.IMWRITE_JPEG_QUALITY, self.kalite])
        if ok:
            with self._kosul:
                self._jpeg, self._no = jpeg.tobytes(), self._no + 1
                self._kosul.notify_all()

    def bekle(self, son_no: int):
        with self._kosul:
            self._kosul.wait_for(lambda: self._no != son_no, timeout=1.0)
            return self._jpeg, self._no

    def kapat(self):
        self.sunucu.shutdown()
