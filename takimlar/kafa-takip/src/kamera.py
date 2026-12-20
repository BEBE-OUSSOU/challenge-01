"""Kamera kaynakları. Her kaynakta en son kare bir arka plan iş parçacığında tutulur; böylece
robot, OpenCV'nin tamponunda bekleyen eski karelere değil o anki görüntüye tepki verir.

--kamera değerleri:
  0, 1, ...            USB kamera / dizüstü kamerası (V4L2 indeksi)
  /dev/video2          V4L2 aygıt yolu
  http://IP:81/stream  ESP32-CAM (Arduino "CameraWebServer" örneğinin MJPEG yayını)
  imx219               O1'in MIPI CSI kamerası (IMX219), TI GStreamer boru hattı
  dosya.mp4            video dosyası (deneme için)
"""
from __future__ import annotations

import threading
import time

import cv2

IMX219_BORU_HATTI = (
    "v4l2src device=/dev/video-imx219-cam0 ! "
    "video/x-bayer,width=1920,height=1080,format=rggb ! "
    "tiovxisp sink_0::device=/dev/v4l-subdev2 sensor-name=SENSOR_SONY_IMX219_RPI "
    "dcc-isp-file=/opt/imaging/imx219/linear/dcc_viss_1920x1080.bin "
    "sink_0::dcc-2a-file=/opt/imaging/imx219/linear/dcc_2a_1920x1080.bin format-msb=7 ! "
    "tiovxmultiscaler ! video/x-raw,format=NV12,width={w},height={h} ! "
    "videoconvert ! video/x-raw,format=BGR ! appsink drop=true sync=false"
)


def kaynak_ac(kaynak: str, genislik: int, yukseklik: int) -> cv2.VideoCapture:
    if kaynak == "imx219":
        return cv2.VideoCapture(IMX219_BORU_HATTI.format(w=genislik, h=yukseklik), cv2.CAP_GSTREAMER)
    if kaynak.isdigit():
        kap = cv2.VideoCapture(int(kaynak))
    else:
        kap = cv2.VideoCapture(kaynak)
    if kaynak.isdigit() or kaynak.startswith("/dev/video"):
        kap.set(cv2.CAP_PROP_FRAME_WIDTH, genislik)
        kap.set(cv2.CAP_PROP_FRAME_HEIGHT, yukseklik)
    kap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
    return kap


class Kamera:
    def __init__(self, kaynak: str = "0", genislik: int = 640, yukseklik: int = 480):
        self.kaynak = kaynak
        self.kap = kaynak_ac(kaynak, genislik, yukseklik)
        if not self.kap.isOpened():
            raise RuntimeError(f"Kamera açılamadı: {kaynak}")
        self.dosya = not (kaynak.isdigit() or kaynak.startswith(("/dev/", "http", "rtsp")) or kaynak == "imx219")
        self._kare = None
        self._no = 0
        self._kilit = threading.Lock()
        self._calisiyor = True
        threading.Thread(target=self._dongu, daemon=True).start()

    def _dongu(self):
        while self._calisiyor:
            ok, kare = self.kap.read()
            if not ok:
                if self.dosya:            # video bitti: başa sar
                    self.kap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                time.sleep(0.01)
                continue
            with self._kilit:
                self._kare = kare
                self._no += 1
            if self.dosya:
                time.sleep(1 / 30)

    def oku(self, son_no: int = -1, zaman_asimi: float = 2.0):
        """Yeni bir kare gelene kadar bekler; (kare, kare_no) döndürür."""
        bitis = time.monotonic() + zaman_asimi
        while time.monotonic() < bitis:
            with self._kilit:
                if self._kare is not None and self._no != son_no:
                    return self._kare.copy(), self._no
            time.sleep(0.002)
        return None, son_no

    def kapat(self):
        self._calisiyor = False
        self.kap.release()
