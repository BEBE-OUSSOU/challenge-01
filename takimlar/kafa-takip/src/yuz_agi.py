"""MediaPipe FaceMesh (468 nokta) için ROI hesabı, kırpma ve çıktı dönüşümü.

Model: model/yuz_agi.onnx (192x192, RGB, [0, 1]). ROI, yüz tespitinden (ilk kare) ya da bir önceki
karenin noktalarından (takip) hesaplanır; MediaPipe'ın face_landmark_front grafiğiyle aynı kurallar:
dönüş açısı gözlerden, kare kutu, 1.5 kat büyütme.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import cv2
import numpy as np

from cikarim import OnnxModel

GIRIS = 192
SAG_GOZ_KOSESI, SOL_GOZ_KOSESI = 33, 263


@dataclass
class Roi:
    cx: float     # piksel
    cy: float
    boyut: float  # kare kenar uzunluğu, piksel
    aci: float    # radyan, saat yönünde


def _aci(x0, y0, x1, y1) -> float:
    a = -math.atan2(-(y1 - y0), x1 - x0)
    return (a + math.pi) % (2 * math.pi) - math.pi


def roi_tespitten(kutu, noktalar, w: int, h: int, olcek: float = 1.5) -> Roi:
    x0, y0, x1, y1 = kutu
    aci = _aci(noktalar[0, 0] * w, noktalar[0, 1] * h, noktalar[1, 0] * w, noktalar[1, 1] * h)
    boyut = max((x1 - x0) * w, (y1 - y0) * h) * olcek
    return Roi((x0 + x1) / 2 * w, (y0 + y1) / 2 * h, boyut, aci)


def roi_noktalardan(noktalar_px: np.ndarray, olcek: float = 1.5) -> Roi:
    """Önceki karenin 468 noktasından yeni ROI (takip modu)."""
    p0, p1 = noktalar_px[SAG_GOZ_KOSESI], noktalar_px[SOL_GOZ_KOSESI]
    aci = _aci(p0[0], p0[1], p1[0], p1[1])
    xmin, ymin = noktalar_px[:, :2].min(0)
    xmax, ymax = noktalar_px[:, :2].max(0)
    boyut = max(xmax - xmin, ymax - ymin) * olcek
    return Roi((xmin + xmax) / 2, (ymin + ymax) / 2, boyut, aci)


def _cikti_goruntu_matrisi(roi: Roi) -> np.ndarray:
    """192x192 kırpıntı pikselini görüntü pikseline götüren 2x3 afin matris."""
    c, s = math.cos(roi.aci), math.sin(roi.aci)
    k = roi.boyut / GIRIS
    return np.array([[c * k, -s * k, roi.cx - (c * k * GIRIS / 2 - s * k * GIRIS / 2)],
                     [s * k, c * k, roi.cy - (s * k * GIRIS / 2 + c * k * GIRIS / 2)]],
                    dtype=np.float64)


class YuzAgi:
    def __init__(self, model: OnnxModel, varlik_esigi: float = 0.5):
        self.model = model
        self.varlik_esigi = varlik_esigi

    def calistir(self, goruntu_bgr: np.ndarray, roi: Roi) -> tuple[np.ndarray | None, float]:
        """(468x3 piksel noktalar ya da None, yüz varlık skoru) döndürür."""
        m = _cikti_goruntu_matrisi(roi)
        ters = cv2.invertAffineTransform(m)
        kirpinti = cv2.warpAffine(goruntu_bgr, ters, (GIRIS, GIRIS), flags=cv2.INTER_LINEAR,
                                  borderMode=cv2.BORDER_CONSTANT)
        rgb = cv2.cvtColor(kirpinti, cv2.COLOR_BGR2RGB).astype(np.float32) / 255.0
        noktalar, varlik = self.model.calistir(rgb.transpose(2, 0, 1)[None])
        skor = float(1.0 / (1.0 + np.exp(-varlik.reshape(-1)[0])))
        if skor < self.varlik_esigi:
            return None, skor
        p = noktalar.reshape(468, 3).astype(np.float64)
        xy = p[:, :2] @ m[:, :2].T + m[:, 2]
        z = p[:, 2:3] * (roi.boyut / GIRIS)
        return np.hstack([xy, z]), skor
