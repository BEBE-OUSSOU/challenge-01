"""Arduino ile seri haberleşme (Arduino yazılımı: src/arduino/; protokol: docs/README.md).

Satır tabanlı, okunabilir protokol (115200 baud):
  D<yaw>,<pitch>\\n   servoları bu kadar derece döndür (göreli; kamera robotun üstündeyken)
  A<yaw>,<pitch>\\n   servoları merkezden bu açıya getir (mutlak; kamera sabitken)
  N\\n                hedef yok: servolar yerinde kalır
  C\\n                servoları merkeze al
Arduino her satıra "OK <pan> <tilt>" ile yanıt verir (yalnızca bilgi amaçlı).
"""
from __future__ import annotations

import time


class SeriBaglanti:
    def __init__(self, port: str, baud: int = 115200, en_sik_hz: float = 50.0):
        import serial  # pyserial
        self.port = serial.serial_for_url(port, baud, timeout=0, write_timeout=0.05)
        time.sleep(2.0)   # Arduino seri port açılınca yeniden başlar
        self.aralik = 1.0 / en_sik_hz
        self._son = 0.0
        self.gonder("C")

    def gonder(self, satir: str) -> None:
        simdi = time.monotonic()
        if satir not in ("C",) and simdi - self._son < self.aralik:
            return
        self._son = simdi
        try:
            self.port.write((satir + "\n").encode("ascii"))
            self.port.reset_input_buffer()
        except Exception as hata:  # kablo çıkarsa uygulama durmasın
            print(f"seri port hatası: {hata}")

    def goreli(self, yaw: float, pitch: float) -> None:
        self.gonder(f"D{yaw:.2f},{pitch:.2f}")

    def mutlak(self, yaw: float, pitch: float) -> None:
        self.gonder(f"A{yaw:.2f},{pitch:.2f}")

    def hedef_yok(self) -> None:
        self.gonder("N")

    def kapat(self) -> None:
        try:
            self.gonder("C")
            self.port.close()
        except Exception:
            pass
