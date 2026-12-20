#!/usr/bin/env python3
"""test-seti/ üzerinde hedef noktası (alnın üst ortası) tahminini değerlendirir ve sonuc.json yazar.

Test seti biçimi (test-seti/README.md):
  goruntuler/<ad>.jpg|png
  etiketler/<ad>.txt   her kafa için bir satır: "0 cx cy w h tx ty"
                       (YOLO kutusu + hedef noktası; hepsi görüntü boyutuna bölünmüş, 0..1)

Ana metrik PCK@0.1: hedef noktası tahmini, gerçek noktaya kafa kutusu yüksekliğinin %10'undan
yakınsa doğru sayılır (insan kafası ~23 cm -> ~2,3 cm). Paydada tüm etiketli kafalar vardır;
bulunamayan kafa yanlış sayılır. Ek metrikler: PCK@0.05, PCK@0.2, ortalama normalize hata,
tespit duyarlılığı (recall) ve kesinliği (precision), gecikme.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kafa_tepesi import KafaTepesiTakipci  # noqa: E402

UZANTILAR = (".jpg", ".jpeg", ".png")
ESLESME_ESIGI = 0.5   # bundan uzak tahmin o kafaya ait sayılmaz (kafa yüksekliği oranı)


def etiket_oku(yol: Path, w: int, h: int) -> list[dict]:
    kafalar = []
    if not yol.is_file():
        return kafalar
    for satir in yol.read_text(encoding="utf-8").splitlines():
        p = satir.split()
        if len(p) < 7:
            continue
        cx, cy, bw, bh, tx, ty = map(float, p[1:7])
        kafalar.append({"tepe": np.array([tx * w, ty * h]), "yukseklik": bh * h,
                        "kutu": [(cx - bw / 2) * w, (cy - bh / 2) * h, (cx + bw / 2) * w, (cy + bh / 2) * h]})
    return kafalar


def esle(tahminler: list[np.ndarray], kafalar: list[dict]) -> list[float | None]:
    """Açgözlü eşleştirme; her kafa için normalize hata (eşleşmediyse None)."""
    ciftler = []
    for i, t in enumerate(tahminler):
        for j, k in enumerate(kafalar):
            d = float(np.linalg.norm(t - k["tepe"]) / max(k["yukseklik"], 1.0))
            if d < ESLESME_ESIGI:
                ciftler.append((d, i, j))
    hatalar: list[float | None] = [None] * len(kafalar)
    kullanildi = set()
    for d, i, j in sorted(ciftler):
        if i in kullanildi or hatalar[j] is not None:
            continue
        hatalar[j] = d
        kullanildi.add(i)
    return hatalar


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--test-seti", type=Path, required=True)
    a.add_argument("--sonuc", type=Path, required=True, help="yazılacak sonuc.json")
    a.add_argument("--menzil", choices=["uzak", "kisa"], default="uzak")
    a.add_argument("--ofset", type=float, default=0.0)
    a.add_argument("--hizlandirici", choices=["otomatik", "tidl", "cpu"], default="otomatik")
    a.add_argument("--gorsel", type=int, default=20, help="çizimli örnek görüntü sayısı (0: yok)")
    a = a.parse_args()

    takipci = KafaTepesiTakipci(ofset=a.ofset, hizlandirici=a.hizlandirici, menzil=a.menzil, takip=False)
    print(f"Modeller: {takipci.saglayicilar}", flush=True)
    goruntuler = sorted(p for p in (a.test_seti / "goruntuler").iterdir() if p.suffix.lower() in UZANTILAR)
    if not goruntuler:
        sys.exit("test-seti/goruntuler/ içinde görüntü yok")
    cikti = a.sonuc.parent
    cikti.mkdir(parents=True, exist_ok=True)
    gorsel_dizini = cikti / "gorseller"
    if a.gorsel:
        gorsel_dizini.mkdir(exist_ok=True)

    # Isınma: ilk çalıştırma (TIDL'de grafiğin yüklenmesi) ölçüme girmesin
    takipci.isle_hepsi(cv2.imread(str(goruntuler[0])))

    tum_hatalar, gecikmeler = [], []
    tahmin_sayisi = eslesen_tahmin = 0
    kaynaklar = {"yuz_agi": 0, "yuz_tespit": 0}
    satirlar = []
    for sira, yol in enumerate(goruntuler):
        kare = cv2.imread(str(yol))
        if kare is None:
            print(f"okunamadı: {yol.name}")
            continue
        h, w = kare.shape[:2]
        t = time.perf_counter()
        sonuclar = takipci.isle_hepsi(kare)
        gecikmeler.append((time.perf_counter() - t) * 1000)
        tahminler = [s.nokta for s in sonuclar]
        for s in sonuclar:
            kaynaklar[s.kaynak] += 1
        kafalar = etiket_oku(a.test_seti / "etiketler" / (yol.stem + ".txt"), w, h)
        hatalar = esle(tahminler, kafalar)
        tum_hatalar.extend(hatalar)
        tahmin_sayisi += len(tahminler)
        eslesen_tahmin += sum(e is not None for e in hatalar)
        for k, e in zip(kafalar, hatalar):
            satirlar.append([yol.name, f"{k['tepe'][0]:.1f}", f"{k['tepe'][1]:.1f}",
                             "" if e is None else f"{e:.4f}"])
        if a.gorsel and sira < a.gorsel:
            for k in kafalar:
                x0, y0, x1, y1 = map(int, k["kutu"])
                cv2.rectangle(kare, (x0, y0), (x1, y1), (0, 200, 0), 1)
                cv2.circle(kare, tuple(int(v) for v in k["tepe"]), 5, (0, 200, 0), 2)
            for p in tahminler:
                x, y = int(p[0]), int(p[1])
                cv2.line(kare, (x - 12, y), (x + 12, y), (0, 0, 255), 2)
                cv2.line(kare, (x, y - 12), (x, y + 12), (0, 0, 255), 2)
            cv2.imwrite(str(gorsel_dizini / (yol.stem + ".jpg")), kare)

    n = len(tum_hatalar)
    eslesen = [e for e in tum_hatalar if e is not None]

    def pck(esik):
        return sum(e is not None and e < esik for e in tum_hatalar) / max(n, 1)

    gecikme = np.array(gecikmeler)
    sonuc = {
        "metrik_adi": "PCK@0.1 (hedef noktası)",
        "metrik_degeri": round(pck(0.1), 4),
        "fps": round(1000.0 / gecikme.mean(), 2),
        "gecikme_ort_ms": round(float(gecikme.mean()), 2),
        "gecikme_p95_ms": round(float(np.percentile(gecikme, 95)), 2),
        "ornek_sayisi": len(gecikmeler),
        "ek_metrikler": {
            "PCK@0.05": round(pck(0.05), 4),
            "PCK@0.2": round(pck(0.2), 4),
            "ortalama_normalize_hata": round(float(np.mean(eslesen)), 4) if eslesen else 1.0,
            "tespit_duyarliligi": round(len(eslesen) / max(n, 1), 4),
            "tespit_kesinligi": round(eslesen_tahmin / max(tahmin_sayisi, 1), 4),
            "kafa_sayisi": n,
            "yuz_agi_ile_bulunan": kaynaklar["yuz_agi"],
            "yedek_ile_bulunan": kaynaklar["yuz_tespit"],
        },
    }
    a.sonuc.write_text(json.dumps(sonuc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with open(cikti / "tahminler.csv", "w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows([["goruntu", "tepe_x", "tepe_y", "normalize_hata"], *satirlar])
    (cikti / "modeller.txt").write_text(takipci.saglayicilar + "\n", encoding="utf-8")
    print(json.dumps(sonuc, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
