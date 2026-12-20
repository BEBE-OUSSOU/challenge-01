"""BlazeFace (MediaPipe kısa menzilli yüz tespiti) için ön ve son işleme.

İki model desteklenir (ikisi de RGB, [-1, 1] girişli):
  model/yuz_tespit_uzak.onnx  192x192, yaklaşık 5 m'ye kadar (varsayılan, robot için)
  model/yuz_tespit_kisa.onnx  128x128, yaklaşık 2 m'ye kadar, daha hızlı
Grafın sonundaki yeniden biçimlendirme katmanları TIDL için kesildiğinden model tahmin kafalarının
ham Conv çıktılarını (reg_<ızgara>, cls_<ızgara>) verir; burada birleştirilir. Izgara düzeni
model çıktılarından okunur.
Çıktı: her yüz için normalize [0, 1] kutu ve 6 anahtar nokta
(0 sağ göz, 1 sol göz, 2 burun ucu, 3 ağız, 4 sağ kulak, 5 sol kulak).
"""
from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np

from cikarim import OnnxModel

RAW_SKOR_SINIRI = 80.0   # float32'de taşmayı önler (MediaPipe 100 kullanır)


def capalar(izgaralar: list[tuple[int, int]]) -> np.ndarray:
    """MediaPipe SsdAnchorsCalculator ile aynı sırada çapa merkezleri.

    izgaralar: [(ızgara boyutu, hücre başına çapa sayısı), ...], büyük ızgara önce.
    Kısa menzil: [(16, 2), (8, 6)] -> 896 çapa; uzak menzil: [(48, 1)] -> 2304 çapa.
    """
    liste = []
    for boyut, sayi in izgaralar:
        for y in range(boyut):
            for x in range(boyut):
                liste.extend([((x + 0.5) / boyut, (y + 0.5) / boyut)] * sayi)
    return np.array(liste, dtype=np.float32)


@dataclass
class Yuz:
    kutu: np.ndarray        # [xmin, ymin, xmax, ymax], normalize
    noktalar: np.ndarray    # (6, 2), normalize
    skor: float


class YuzTespit:
    def __init__(self, model: OnnxModel, esik: float = 0.5, nms_esigi: float = 0.3):
        self.model = model
        self.esik = esik
        self.nms_esigi = nms_esigi
        self.giris = model.oturum.get_inputs()[0].shape[2]
        cikislar = model.oturum.get_outputs()
        self._reg = [i for i, c in enumerate(cikislar) if c.name.startswith("reg")]
        self._cls = [i for i, c in enumerate(cikislar) if c.name.startswith("cls")]
        # ızgara boyutunu ve hücre başına çapa sayısını gerçek çıktı şekillerinden öğren
        deneme = model.calistir(np.zeros((1, 3, self.giris, self.giris), np.float32))
        izgaralar = [(deneme[i].shape[2], deneme[i].shape[1]) for i in self._cls]
        self.capalar = capalar(izgaralar)

    def on_isle(self, goruntu_bgr: np.ndarray) -> tuple[np.ndarray, tuple[float, float, float, float]]:
        """En-boy oranını koruyarak model girişine sığdırır (letterbox)."""
        GIRIS = self.giris
        h, w = goruntu_bgr.shape[:2]
        olcek = GIRIS / max(h, w)
        yw, yh = round(w * olcek), round(h * olcek)
        kucuk = cv2.resize(goruntu_bgr, (yw, yh), interpolation=cv2.INTER_AREA)
        tuval = np.zeros((GIRIS, GIRIS, 3), dtype=np.uint8)
        ox, oy = (GIRIS - yw) // 2, (GIRIS - yh) // 2
        tuval[oy:oy + yh, ox:ox + yw] = kucuk
        rgb = cv2.cvtColor(tuval, cv2.COLOR_BGR2RGB).astype(np.float32)
        x = (rgb / 127.5 - 1.0).transpose(2, 0, 1)[None]
        # letterbox'ı geri almak için: normalize koordinat = (u - ox/128) / (yw/128)
        return x, (ox / GIRIS, oy / GIRIS, yw / GIRIS, yh / GIRIS)

    def tespit(self, goruntu_bgr: np.ndarray) -> list[Yuz]:
        x, (ox, oy, sw, sh) = self.on_isle(goruntu_bgr)
        cikti = self.model.calistir(x)
        reg = np.concatenate([cikti[i].transpose(0, 2, 3, 1).reshape(-1, 16) for i in self._reg])
        cls = np.concatenate([cikti[i].transpose(0, 2, 3, 1).reshape(-1) for i in self._cls])
        skor = 1.0 / (1.0 + np.exp(-np.clip(cls, -RAW_SKOR_SINIRI, RAW_SKOR_SINIRI)))
        secili = np.nonzero(skor >= self.esik)[0]
        if secili.size == 0:
            return []
        r, c, s = reg[secili] / self.giris, self.capalar[secili], skor[secili]
        cx, cy = r[:, 0] + c[:, 0], r[:, 1] + c[:, 1]
        kutular = np.stack([cx - r[:, 2] / 2, cy - r[:, 3] / 2, cx + r[:, 2] / 2, cy + r[:, 3] / 2], 1)
        noktalar = r[:, 4:16].reshape(-1, 6, 2) + c[:, None, :]
        # letterbox'ı geri al
        kutular[:, [0, 2]] = (kutular[:, [0, 2]] - ox) / sw
        kutular[:, [1, 3]] = (kutular[:, [1, 3]] - oy) / sh
        noktalar[..., 0] = (noktalar[..., 0] - ox) / sw
        noktalar[..., 1] = (noktalar[..., 1] - oy) / sh
        return self._agirlikli_nms(kutular, noktalar, s)

    def _agirlikli_nms(self, kutular, noktalar, skorlar) -> list[Yuz]:
        """MediaPipe'taki gibi ağırlıklı NMS: çakışan tespitlerin skorla ağırlıklı ortalaması."""
        sira = np.argsort(-skorlar)
        kalan = list(sira)
        sonuc = []
        alan = (kutular[:, 2] - kutular[:, 0]) * (kutular[:, 3] - kutular[:, 1])
        while kalan:
            i = kalan[0]
            ix1 = np.maximum(kutular[i, 0], kutular[kalan, 0])
            iy1 = np.maximum(kutular[i, 1], kutular[kalan, 1])
            ix2 = np.minimum(kutular[i, 2], kutular[kalan, 2])
            iy2 = np.minimum(kutular[i, 3], kutular[kalan, 3])
            kesisim = np.clip(ix2 - ix1, 0, None) * np.clip(iy2 - iy1, 0, None)
            iou = kesisim / (alan[i] + alan[kalan] - kesisim + 1e-9)
            grup = [k for k, v in zip(kalan, iou) if v > self.nms_esigi]
            a = skorlar[grup][:, None]
            kutu = (kutular[grup] * a).sum(0) / a.sum()
            nokta = (noktalar[grup] * a[:, :, None]).sum(0) / a.sum()
            sonuc.append(Yuz(kutu, nokta, float(skorlar[i])))
            kalan = [k for k, v in zip(kalan, iou) if v <= self.nms_esigi]
        return sonuc
