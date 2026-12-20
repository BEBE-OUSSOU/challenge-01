#!/usr/bin/env python3
"""Kafanın ön üstünü (alın) takip eden 2 serbestlik dereceli (yaw/pitch) robot: canlı uygulama.

Kameradan gelen her karede hedef noktasını (alnın üst ortası) bulur, üstüne bir nişangâh çizer, noktanın kamera
eksenine göre yaw/pitch açısını hesaplar ve Arduino'ya servo komutu gönderir. Görüntü tarayıcıdan
(http://<kart-ip>:8080) ya da --goster ile pencerede izlenir.

Örnekler (takım klasöründen):
  python3 src/uygulama.py --kamera 0                                # USB kamera, yalnızca görüntü
  python3 src/uygulama.py --kamera imx219 --seri /dev/ttyACM0       # CSI kamera + robot
  python3 src/uygulama.py --kamera http://192.168.4.1:81/stream --hfov 66 --vfov 50
  python src/uygulama.py --kamera 0 --goster --ayna                 # dizüstü bilgisayarda
"""
from __future__ import annotations

import argparse
import math
import sys
import time
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kafa_tepesi import KafaTepesiTakipci  # noqa: E402
from kamera import Kamera  # noqa: E402

KIRMIZI, BEYAZ, YESIL, SARI, SIYAH = (0, 0, 255), (255, 255, 255), (0, 200, 0), (0, 255, 255), (0, 0, 0)


def nisangah_ciz(kare, x, y, r):
    """Küçük nişangâh: ince halka, ortası boş dört kısa çizgi ve hedefte parlayan kırmızı nokta.
    Çizgiler ince bir koyu kenarla çizilir; açık ve koyu arka planda da seçilir."""
    x, y, r = int(round(x)), int(round(y)), max(9, int(r))
    ic, dis = max(3, int(r * 0.45)), int(r * 1.45)          # çizgilerin iç ve dış ucu
    cizgiler = [((x - dis, y), (x - ic, y)), ((x + ic, y), (x + dis, y)),
                ((x, y - dis), (x, y - ic)), ((x, y + ic), (x, y + dis))]
    for renk, kalinlik in ((SIYAH, 3), (BEYAZ, 1)):          # koyu kenar, üstüne ince açık çizgi
        cv2.circle(kare, (x, y), r, renk, kalinlik, cv2.LINE_AA)
        for p1, p2 in cizgiler:
            cv2.line(kare, p1, p2, renk, kalinlik, cv2.LINE_AA)
    # parlama: yarı saydam kırmızı hale + parlak çekirdek
    hale = kare.copy()
    cv2.circle(hale, (x, y), max(4, r // 3), KIRMIZI, -1, cv2.LINE_AA)
    cv2.addWeighted(hale, 0.35, kare, 0.65, 0, kare)
    cv2.circle(kare, (x, y), max(2, r // 6), KIRMIZI, -1, cv2.LINE_AA)
    cv2.circle(kare, (x, y), 1, (200, 200, 255), -1, cv2.LINE_AA)


def arti_ciz(kare, x, y, boyut, renk, kalinlik=2):
    x, y = int(round(x)), int(round(y))
    cv2.line(kare, (x - boyut, y), (x + boyut, y), renk, kalinlik, cv2.LINE_AA)
    cv2.line(kare, (x, y - boyut), (x, y + boyut), renk, kalinlik, cv2.LINE_AA)


def aci_hatasi(px, py, w, h, hfov, vfov):
    """Noktanın kamera eksenine göre açısı (derece). +yaw sağ, +pitch yukarı. İğne deliği modeli."""
    fx = (w / 2) / math.tan(math.radians(hfov / 2))
    fy = (h / 2) / math.tan(math.radians(vfov / 2))
    return (math.degrees(math.atan((px - w / 2) / fx)),
            -math.degrees(math.atan((py - h / 2) / fy)))


def arguman_al():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = a.add_argument_group("kamera")
    g.add_argument("--kamera", default="0", help="0, /dev/video2, imx219, http://IP:81/stream ya da video dosyası")
    g.add_argument("--genislik", type=int, default=640)
    g.add_argument("--yukseklik", type=int, default=480)
    g.add_argument("--hfov", type=float, default=60.0, help="kameranın yatay görüş açısı (derece)")
    g.add_argument("--vfov", type=float, default=45.0, help="kameranın dikey görüş açısı (derece)")
    g.add_argument("--ayna", action="store_true", help="görüntüyü yatay çevir (dizüstü kamerası)")
    g = a.add_argument_group("model")
    g.add_argument("--menzil", choices=["uzak", "kisa"], default="uzak",
                   help="uzak: ~5 m'ye kadar (varsayılan), kisa: ~2 m, daha hızlı")
    g.add_argument("--ofset", type=float, default=0.0,
                   help="hedefi kafa ekseninde kaydır (yüz uzunluğu oranı): 0 alnın üstü, + yukarı, - aşağı")
    g.add_argument("--hizlandirici", choices=["otomatik", "tidl", "cpu"], default="otomatik")
    g = a.add_argument_group("robot")
    g.add_argument("--seri", default=None, help="Arduino seri portu, ör. /dev/ttyACM0 ya da COM5")
    g.add_argument("--baud", type=int, default=115200)
    g.add_argument("--mod", choices=["goreli", "mutlak"], default="goreli",
                   help="goreli: kamera robotun üstünde (kapalı döngü); mutlak: kamera sabit")
    g.add_argument("--kazanc", type=float, default=0.35, help="göreli modda P kazancı")
    g.add_argument("--olu-bolge", type=float, default=1.5, help="bu açının altındaki hatada kıpırdama (derece)")
    g.add_argument("--azami-adim", type=float, default=6.0, help="bir karede en fazla dönüş (derece)")
    g.add_argument("--ters-yaw", action="store_true", help="yaw servosu ters takılıysa")
    g.add_argument("--ters-pitch", action="store_true", help="pitch servosu ters takılıysa")
    g.add_argument("--yumusatma", type=float, default=0.4, help="nokta için üstel ortalama 0..1")
    g = a.add_argument_group("görüntü")
    g.add_argument("--yayin-portu", type=int, default=8080, help="MJPEG yayını portu (0: kapalı)")
    g.add_argument("--goster", action="store_true", help="OpenCV penceresinde göster")
    g.add_argument("--ag-ciz", action="store_true", help="468 yüz noktasını da çiz")
    g.add_argument("--sure", type=float, default=0, help="bu kadar saniye sonra çık (0: sonsuz)")
    return a.parse_args()


def main():
    a = arguman_al()
    takipci = KafaTepesiTakipci(ofset=a.ofset, hizlandirici=a.hizlandirici, menzil=a.menzil)
    print(f"Modeller: {takipci.saglayicilar}")
    kamera = Kamera(a.kamera, a.genislik, a.yukseklik)
    seri = None
    if a.seri:
        from seri import SeriBaglanti
        seri = SeriBaglanti(a.seri, a.baud)
        print(f"Arduino: {a.seri} ({a.mod} mod)")
    yayin = None
    if a.yayin_portu:
        from yayin import MjpegYayin
        yayin = MjpegYayin(a.yayin_portu)

    yumusak = None
    no, baslangic = -1, time.monotonic()
    fps, sayac, fps_t = 0.0, 0, time.monotonic()
    yon_yaw = -1.0 if a.ters_yaw else 1.0
    yon_pitch = -1.0 if a.ters_pitch else 1.0
    try:
        while True:
            kare, no = kamera.oku(no)
            if kare is None:
                print("Kameradan görüntü gelmiyor...")
                continue
            if a.ayna:
                kare = cv2.flip(kare, 1)
            h, w = kare.shape[:2]
            t0 = time.perf_counter()
            sonuc = takipci.isle(kare)
            sure_ms = (time.perf_counter() - t0) * 1000

            yaw = pitch = None
            if sonuc.nokta is not None:
                p = np.clip(sonuc.nokta, [0, 0], [w - 1, h - 1])
                yumusak = p if yumusak is None else a.yumusatma * yumusak + (1 - a.yumusatma) * p
                yaw, pitch = aci_hatasi(yumusak[0], yumusak[1], w, h, a.hfov, a.vfov)
                if seri:
                    if a.mod == "goreli":
                        def adim(hata):
                            if abs(hata) < a.olu_bolge:
                                return 0.0
                            return max(-a.azami_adim, min(a.azami_adim, a.kazanc * hata))
                        seri.goreli(yon_yaw * adim(yaw), yon_pitch * adim(pitch))
                    else:
                        seri.mutlak(yon_yaw * yaw, yon_pitch * pitch)
                if a.ag_ciz and sonuc.noktalar is not None:
                    for q in sonuc.noktalar[::3, :2]:
                        cv2.circle(kare, (int(q[0]), int(q[1])), 1, YESIL, -1)
                yuz_genisligi = (sonuc.kutu[2] - sonuc.kutu[0]) if sonuc.kutu is not None else w / 8
                nisangah_ciz(kare, yumusak[0], yumusak[1], 0.16 * yuz_genisligi)
            else:
                yumusak = None
                if seri:
                    seri.hedef_yok()

            sayac += 1
            if time.monotonic() - fps_t >= 1.0:
                fps, sayac, fps_t = sayac / (time.monotonic() - fps_t), 0, time.monotonic()
            arti_ciz(kare, w / 2, h / 2, 8, BEYAZ, 1)
            durum = (f"yaw {yaw:+5.1f}  pitch {pitch:+5.1f}" if yaw is not None else "hedef yok")
            cv2.putText(kare, f"{durum} | {fps:4.1f} FPS | {sure_ms:4.0f} ms", (8, 22),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, SARI, 2, cv2.LINE_AA)
            cv2.putText(kare, takipci.saglayicilar, (8, h - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.45, BEYAZ, 1,
                        cv2.LINE_AA)
            if yayin:
                yayin.koy(kare)
            if a.goster:
                cv2.imshow("kafa takibi", kare)
                if cv2.waitKey(1) & 0xFF in (ord("q"), 27):
                    break
            elif sayac == 0:
                print(f"{durum} | {fps:4.1f} FPS | {sure_ms:4.0f} ms")
            if a.sure and time.monotonic() - baslangic > a.sure:
                break
    except KeyboardInterrupt:
        pass
    finally:
        kamera.kapat()
        if seri:
            seri.kapat()
        if yayin:
            yayin.kapat()
        if a.goster:
            cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
