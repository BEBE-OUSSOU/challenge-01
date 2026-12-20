"""Takip HUD'u: gimbal/kamera podu ekranı tarzında bilgi katmanı.

Ekranda gösterilenler (hepsi canlı ölçümdür):
  - Üstte AZ (yaw), sağda EL (pitch) şeridi: hedefin kamera eksenine göre açısı (derece).
  - Ortada sabit nişan işareti (kamera ekseni), hedefte nişangâh ve aralarında kesikli kılavuz çizgi.
  - Yüzün çevresinde köşe parantezli takip kapısı.
  - Durum: ARAMA (hedef yok), TAKIP (hedef var), KILIT (açı hatası ölü bölgenin içinde).
  - Sol blok: mod, güven, tahmini mesafe, kilit süresi. Sağ blok: FPS, gecikme, hızlandırıcı, çözünürlük.
Yalnızca OpenCV çizim işlevleri kullanılır; tam kare kopyalama/karıştırma yapılmaz (kartta hızlı kalsın).
Hershey yazı tipleri Türkçe karakter içermediği için ekran yazıları ASCII'dir (TAKIP, KILIT ...).
"""
from __future__ import annotations

import math
import time

import cv2
import numpy as np

YESIL = (110, 255, 90)
KEHRIBAR = (0, 190, 255)
KIRMIZI = (60, 60, 255)
BEYAZ = (235, 235, 235)
SIYAH = (0, 0, 0)
YAZI = cv2.FONT_HERSHEY_SIMPLEX
YUZ_GENISLIGI_M = 0.14   # yanaktan yanağa ortalama yüz genişliği (mesafe tahmini için)


def _yazi(kare, metin, xy, olcek, renk, kalinlik=1, hiza="sol"):
    (tw, th), _ = cv2.getTextSize(metin, YAZI, olcek, kalinlik)
    x, y = xy
    if hiza == "orta":
        x -= tw // 2
    elif hiza == "sag":
        x -= tw
    cv2.putText(kare, metin, (x, y), YAZI, olcek, SIYAH, kalinlik + 2, cv2.LINE_AA)
    cv2.putText(kare, metin, (x, y), YAZI, olcek, renk, kalinlik, cv2.LINE_AA)
    return tw


def _cizgi(kare, a, b, renk, k=1):
    cv2.line(kare, a, b, SIYAH, k + 2, cv2.LINE_AA)
    cv2.line(kare, a, b, renk, k, cv2.LINE_AA)


def _kesikli(kare, a, b, renk, parca=8, bosluk=6):
    a, b = np.array(a, float), np.array(b, float)
    uzunluk = np.linalg.norm(b - a)
    if uzunluk < 1:
        return
    yon = (b - a) / uzunluk
    t = 0.0
    while t < uzunluk:
        p1 = a + yon * t
        p2 = a + yon * min(t + parca, uzunluk)
        cv2.line(kare, tuple(int(v) for v in p1), tuple(int(v) for v in p2), renk, 1, cv2.LINE_AA)
        t += parca + bosluk


def _koseler(kare, x0, y0, x1, y1, uzun, renk, k=2):
    for (cx, cy, dx, dy) in ((x0, y0, 1, 1), (x1, y0, -1, 1), (x0, y1, 1, -1), (x1, y1, -1, -1)):
        _cizgi(kare, (cx, cy), (cx + dx * uzun, cy), renk, k)
        _cizgi(kare, (cx, cy), (cx, cy + dy * uzun), renk, k)


def nisangah(kare, x, y, r):
    """Hedefteki küçük nişangâh: ince halka, ortası boş dört çizgi, parlayan kırmızı nokta."""
    x, y, r = int(round(x)), int(round(y)), max(9, int(r))
    ic, dis = max(3, int(r * 0.45)), int(r * 1.45)
    cizgiler = [((x - dis, y), (x - ic, y)), ((x + ic, y), (x + dis, y)),
                ((x, y - dis), (x, y - ic)), ((x, y + ic), (x, y + dis))]
    for renk, kalinlik in ((SIYAH, 3), (BEYAZ, 1)):
        cv2.circle(kare, (x, y), r, renk, kalinlik, cv2.LINE_AA)
        for p1, p2 in cizgiler:
            cv2.line(kare, p1, p2, renk, kalinlik, cv2.LINE_AA)
    # parlama yalnızca noktanın çevresindeki küçük bölgede karıştırılır
    hr = max(4, r // 3)
    h, w = kare.shape[:2]
    x0, y0, x1, y1 = max(0, x - hr - 1), max(0, y - hr - 1), min(w, x + hr + 2), min(h, y + hr + 2)
    if x1 > x0 and y1 > y0:
        bolge = kare[y0:y1, x0:x1]
        hale = bolge.copy()
        cv2.circle(hale, (x - x0, y - y0), hr, (0, 0, 255), -1, cv2.LINE_AA)
        cv2.addWeighted(hale, 0.35, bolge, 0.65, 0, bolge)
    cv2.circle(kare, (x, y), max(2, r // 6), (0, 0, 255), -1, cv2.LINE_AA)
    cv2.circle(kare, (x, y), 1, (200, 200, 255), -1, cv2.LINE_AA)


class Hud:
    def __init__(self, hfov: float, vfov: float, olu_bolge: float = 1.5, hizlandirici: str = "CPU"):
        self.hfov, self.vfov, self.olu_bolge = hfov, vfov, olu_bolge
        self.hizlandirici = hizlandirici
        self.kilit_baslangic = None
        self.kare_no = 0

    # ------------------------------------------------------------------ şeritler
    def _az_seridi(self, kare, s, yaw, renk):
        h, w = kare.shape[:2]
        orta, yari, y = w // 2, int(w * 0.27), int(30 * s)
        _cizgi(kare, (orta - yari, y), (orta + yari, y), YESIL)
        derece_px = yari / (self.hfov / 2)
        for d in range(-int(self.hfov // 2), int(self.hfov // 2) + 1):
            if d % 5:
                continue
            x = int(orta + d * derece_px)
            uzun = int((9 if d % 10 == 0 else 5) * s)
            _cizgi(kare, (x, y), (x, y - uzun), YESIL)
            if d % 10 == 0 and abs(d) < self.hfov / 2 - 2:
                _yazi(kare, f"{abs(d)}", (x, y - int(13 * s)), 0.35 * s, YESIL, 1, "orta")
        cv2.drawMarker(kare, (orta, y + int(5 * s)), YESIL, cv2.MARKER_TRIANGLE_UP, int(8 * s), 1)
        _yazi(kare, "AZ", (orta - yari - int(8 * s), y + int(4 * s)), 0.4 * s, YESIL, 1, "sag")
        if yaw is not None:
            x = int(orta + max(-self.hfov / 2, min(self.hfov / 2, yaw)) * derece_px)
            ucgen = np.array([[x, y + int(3 * s)], [x - int(6 * s), y + int(13 * s)],
                              [x + int(6 * s), y + int(13 * s)]], np.int32)
            cv2.fillPoly(kare, [ucgen], renk, cv2.LINE_AA)

    def _el_seridi(self, kare, s, pitch, renk):
        h, w = kare.shape[:2]
        orta, yari, x = h // 2, int(h * 0.22), w - int(24 * s)
        _cizgi(kare, (x, orta - yari), (x, orta + yari), YESIL)
        derece_px = yari / (self.vfov / 2)
        for d in range(-int(self.vfov // 2), int(self.vfov // 2) + 1):
            if d % 5:
                continue
            yy = int(orta - d * derece_px)
            uzun = int((9 if d % 10 == 0 else 5) * s)
            _cizgi(kare, (x, yy), (x - uzun, yy), YESIL)
            if d % 10 == 0 and abs(d) < self.vfov / 2 - 2:
                _yazi(kare, f"{d:+d}" if d else "0", (x - int(13 * s), yy + int(4 * s)), 0.33 * s, YESIL,
                      1, "sag")
        _yazi(kare, "EL", (x, orta - yari - int(8 * s)), 0.4 * s, YESIL, 1, "orta")
        if pitch is not None:
            yy = int(orta - max(-self.vfov / 2, min(self.vfov / 2, pitch)) * derece_px)
            ucgen = np.array([[x + int(3 * s), yy], [x + int(13 * s), yy - int(6 * s)],
                              [x + int(13 * s), yy + int(6 * s)]], np.int32)
            cv2.fillPoly(kare, [ucgen], renk, cv2.LINE_AA)

    # ------------------------------------------------------------------ ana çizim
    def ciz(self, kare, nokta=None, kutu=None, skor=0.0, yaw=None, pitch=None, fps=0.0, sure_ms=0.0):
        h, w = kare.shape[:2]
        s = w / 640.0
        self.kare_no += 1
        simdi = time.monotonic()

        if nokta is None:
            durum, renk, self.kilit_baslangic = "ARAMA", KEHRIBAR, None
        elif abs(yaw) < self.olu_bolge and abs(pitch) < self.olu_bolge:
            durum, renk = "KILIT", KIRMIZI
            self.kilit_baslangic = self.kilit_baslangic or simdi
        else:
            durum, renk, self.kilit_baslangic = "TAKIP", YESIL, None

        # ekran çerçevesi ve kamera ekseni
        m, uzun = int(10 * s), int(34 * s)
        _koseler(kare, m, m, w - m, h - m, uzun, YESIL, 1)
        cx, cy, g = w // 2, h // 2, int(7 * s)
        for a, b in (((cx - 3 * g, cy), (cx - g, cy)), ((cx + g, cy), (cx + 3 * g, cy)),
                     ((cx, cy - 3 * g), (cx, cy - g)), ((cx, cy + g), (cx, cy + 2 * g))):
            _cizgi(kare, a, b, YESIL)

        self._az_seridi(kare, s, yaw, renk)
        self._el_seridi(kare, s, pitch, renk)

        # hedef: takip kapısı, kılavuz çizgi, nişangâh
        mesafe = None
        if nokta is not None:
            px, py = int(nokta[0]), int(nokta[1])
            if kutu is not None:
                x0, y0, x1, y1 = kutu
                yuz_px = max(1.0, x1 - x0)
                fx = (w / 2) / math.tan(math.radians(self.hfov / 2))
                mesafe = fx * YUZ_GENISLIGI_M / yuz_px
                pay = 0.12 * yuz_px
                x0, y0 = int(x0 - pay), int(min(y0, py) - pay)
                x1, y1 = int(x1 + pay), int(y1 + pay)
                _koseler(kare, x0, y0, x1, y1, max(8, int(0.18 * (x1 - x0))), renk, 2)
                _yazi(kare, durum, (x0, y0 - int(6 * s)), 0.42 * s, renk, 1)
                _yazi(kare, f"{int(skor * 100):02d}%", (x1, y0 - int(6 * s)), 0.4 * s, renk, 1, "sag")
                yuz_genisligi = x1 - x0
            else:
                yuz_genisligi = w / 6
            if durum == "TAKIP":
                _kesikli(kare, (cx, cy), (px, py), YESIL)
            nisangah(kare, px, py, 0.12 * yuz_genisligi)

        # sol blok
        x, y, ara = int(18 * s), int(66 * s), int(17 * s)
        kilit = f"{simdi - self.kilit_baslangic:04.1f}s" if self.kilit_baslangic else "--.-s"
        satirlar = [("MOD", durum, renk), ("HDF", "KAFA" if nokta is not None else "----", YESIL),
                    ("GVN", f"{int(skor * 100):3d}%" if nokta is not None else "  --", YESIL),
                    ("MSF", f"~{mesafe:3.1f}m" if mesafe else " --", YESIL), ("KLT", kilit, YESIL)]
        for i, (etiket, deger, r) in enumerate(satirlar):
            _yazi(kare, etiket, (x, y + i * ara), 0.4 * s, YESIL)
            _yazi(kare, deger, (x + int(40 * s), y + i * ara), 0.4 * s, r)

        # sağ blok
        x = w - int(62 * s)
        satirlar = [("FPS", f"{fps:4.1f}"), ("GCK", f"{sure_ms:3.0f}ms"),
                    ("HZL", self.hizlandirici), ("KMR", f"{w}x{h}")]
        for i, (etiket, deger) in enumerate(satirlar):
            _yazi(kare, etiket, (x - int(70 * s), y + i * ara), 0.4 * s, YESIL)
            _yazi(kare, deger, (x - int(32 * s), y + i * ara), 0.4 * s, YESIL)

        # alt: büyük açı göstergesi, kimlik ve saat
        alt = h - int(20 * s)
        if yaw is not None:
            metin = f"AZ {yaw:+05.1f}   EL {pitch:+05.1f}"
        else:
            metin = "AZ --.-   EL --.-"
        _yazi(kare, metin, (cx, alt), 0.55 * s, renk, 1, "orta")
        if durum == "KILIT" and (self.kare_no // 8) % 2 == 0:   # AZ şeridinin altında yanıp söner
            (tw, th), _ = cv2.getTextSize("KILIT", YAZI, 0.5 * s, 1)
            kx, ky = cx - tw // 2, int(62 * s)
            cv2.rectangle(kare, (kx - 5, ky - th - 5), (kx + tw + 5, ky + 5), KIRMIZI, 1, cv2.LINE_AA)
            _yazi(kare, "KILIT", (kx, ky), 0.5 * s, KIRMIZI, 1)
        _yazi(kare, "T3 GEMSTONE O1 // EDGE AI", (int(18 * s), alt), 0.38 * s, YESIL)
        _yazi(kare, time.strftime("%H:%M:%S") + f"  #{self.kare_no:05d}", (w - int(18 * s), alt),
              0.38 * s, YESIL, 1, "sag")
        return durum
