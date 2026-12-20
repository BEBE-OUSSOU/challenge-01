"""Hedef noktasını (kafanın ön üstü: alnın üst ortası) bulan uçtan uca boru hattı
(yüz tespiti + yüz ağı + takip).

Hedef noktası:
  10. nokta  = alnın üst ortası, yüzün orta çizgisinde (varsayılan hedef, ofset 0)
  152. nokta = çene ucu
  Çene -> alın doğrultusu kafanın eksenidir. İstenirse nokta bu eksen boyunca yüz uzunluğunun
  `ofset` katı kadar kaydırılır (ör. 0.3 -> kafatasının üstü, -0.15 -> alnın ortası); eksen
  kullanıldığı için nokta kafa yana eğilse de kafanın orta çizgisinde kalır.
Yüz ağı çalışmazsa (ör. çok küçük yüz) yedek olarak yüz tespitinin göz ve ağız noktaları kullanılır.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from cikarim import OnnxModel, model_klasoru
from yuz_agi import YuzAgi, roi_noktalardan, roi_tespitten
from yuz_tespit import YuzTespit

ALIN, CENE = 10, 152


@dataclass
class Sonuc:
    nokta: np.ndarray | None = None          # (x, y) piksel; hedef noktası (alnın üst ortası)
    kaynak: str = "yok"                      # "yuz_agi", "yuz_tespit" ya da "yok"
    skor: float = 0.0
    noktalar: np.ndarray | None = None       # 468x3 yüz ağı noktaları (varsa)
    kutu: np.ndarray | None = None           # yüz kutusu, piksel [x0, y0, x1, y1]
    sureler_ms: dict = field(default_factory=dict)


def tepe_noktasi_agdan(noktalar: np.ndarray, ofset: float) -> np.ndarray:
    alin, cene = noktalar[ALIN, :2], noktalar[CENE, :2]
    return alin + ofset * (alin - cene)


def tepe_noktasi_tespitten(noktalar_px: np.ndarray, ofset: float) -> np.ndarray:
    """Yedek: göz ortası ile ağız arasındaki vektörden. Ölçüler yüz ağı sonucuna göre ayarlıdır:
    alın ≈ göz ortası + 1.0 * (göz ortası - ağız), çene ≈ ağız - 0.55 * (göz ortası - ağız)."""
    goz = (noktalar_px[0] + noktalar_px[1]) / 2
    agiz = noktalar_px[3]
    yukari = goz - agiz
    alin = goz + 1.0 * yukari
    cene = agiz - 0.55 * yukari
    return alin + ofset * (alin - cene)


class KafaTepesiTakipci:
    def __init__(self, ofset: float = 0.0, hizlandirici: str = "otomatik",
                 model_dizini: Path | None = None, takip: bool = True, menzil: str = "uzak",
                 tespit_esigi: float = 0.5):
        d = Path(model_dizini) if model_dizini else model_klasoru()
        ad = f"yuz_tespit_{menzil}"
        self.tespit = YuzTespit(OnnxModel(d / f"{ad}.onnx", d / "tidl" / ad, hizlandirici),
                                esik=tespit_esigi)
        self.ag = YuzAgi(OnnxModel(d / "yuz_agi.onnx", d / "tidl" / "yuz_agi", hizlandirici))
        self.ofset = ofset
        self.takip = takip
        self._onceki = None

    @property
    def saglayicilar(self) -> str:
        return f"{self.tespit.model}, {self.ag.model}"

    def sifirla(self) -> None:
        self._onceki = None

    def isle_hepsi(self, goruntu_bgr: np.ndarray) -> list[Sonuc]:
        """Takipsiz: görüntüdeki her yüz için hedef noktası (değerlendirmede kullanılır)."""
        h, w = goruntu_bgr.shape[:2]
        sonuclar = []
        for yuz in self.tespit.tespit(goruntu_bgr):
            s = Sonuc(kutu=yuz.kutu * [w, h, w, h], skor=yuz.skor)
            noktalar, varlik = self.ag.calistir(goruntu_bgr, roi_tespitten(yuz.kutu, yuz.noktalar, w, h))
            if noktalar is not None:
                s.noktalar, s.kaynak = noktalar, "yuz_agi"
                s.nokta = tepe_noktasi_agdan(noktalar, self.ofset)
            else:
                s.kaynak = "yuz_tespit"
                s.nokta = tepe_noktasi_tespitten(yuz.noktalar * [w, h], self.ofset)
            sonuclar.append(s)
        return sonuclar

    def isle(self, goruntu_bgr: np.ndarray) -> Sonuc:
        """Takipli: tek hedef (en büyük yüz). Yüz bulunduktan sonra sonraki karelerde yüz tespiti
        atlanır, ROI bir önceki karenin noktalarından hesaplanır (MediaPipe'taki gibi)."""
        h, w = goruntu_bgr.shape[:2]
        sonuc = Sonuc()
        roi = None
        if self.takip and self._onceki is not None:
            roi = roi_noktalardan(self._onceki)
        else:
            t = time.perf_counter()
            yuzler = self.tespit.tespit(goruntu_bgr)
            sonuc.sureler_ms["yuz_tespit"] = (time.perf_counter() - t) * 1000
            if not yuzler:
                return sonuc
            # En büyük yüzü hedef al
            yuz = max(yuzler, key=lambda y: (y.kutu[2] - y.kutu[0]) * (y.kutu[3] - y.kutu[1]))
            roi = roi_tespitten(yuz.kutu, yuz.noktalar, w, h)
            sonuc.kutu = yuz.kutu * [w, h, w, h]
            sonuc.skor = yuz.skor
            yedek = tepe_noktasi_tespitten(yuz.noktalar * [w, h], self.ofset)

        t = time.perf_counter()
        noktalar, varlik = self.ag.calistir(goruntu_bgr, roi)
        sonuc.sureler_ms["yuz_agi"] = (time.perf_counter() - t) * 1000
        if noktalar is None:
            self._onceki = None
            if sonuc.kutu is not None:            # tespit vardı ama ağ emin değil -> yedek
                sonuc.nokta, sonuc.kaynak = yedek, "yuz_tespit"
                return sonuc
            return self.isle(goruntu_bgr) if self.takip else sonuc   # takip koptu, yeniden tespit
        self._onceki = noktalar if self.takip else None
        sonuc.noktalar = noktalar
        sonuc.nokta = tepe_noktasi_agdan(noktalar, self.ofset)
        sonuc.kaynak = "yuz_agi"
        sonuc.skor = max(sonuc.skor, varlik)
        if sonuc.kutu is None:
            xy = noktalar[:, :2]
            sonuc.kutu = np.concatenate([xy.min(0), xy.max(0)])
        return sonuc
