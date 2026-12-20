#!/usr/bin/env python3
"""test-seti/ hazırlama ve etiketleme aracı (bilgisayarda, ekranlı).

1) Görüntüleri test seti adlandırma kuralına göre kopyalar (ornek_001.jpg ...), en uzun kenarı
   1280 piksele indirir ve EXIF/konum bilgisini atar (görüntü yeniden kodlanır).
2) Her görüntüde, her kafa için:
     - fareyle kafanın tamamını içine alan kutuyu çizin (saçın üstünden çeneye, kulaktan kulağa),
     - sonra kafa tepesinin ön üst noktasına tıklayın.
   Tuşlar: n / boşluk = kaydet ve sonraki, u = son kafayı geri al, s = görüntüyü atla (sil),
           q = çık (kaydedilenler kalır; tekrar çalıştırınca kaldığı yerden devam eder).
Etiket satırı: "0 cx cy w h tx ty" (hepsi 0..1). Yüzü olmayan görüntü boş etiketle kaydedilir.

Kullanım (takım klasöründen):
  python training/test_seti_etiketle.py --kaynak <ham görüntüler> --hedef test-seti
"""
from __future__ import annotations

import argparse
from pathlib import Path

import cv2

UZANTILAR = (".jpg", ".jpeg", ".png")


def hazirla(kaynak: Path, hedef: Path, en_uzun: int) -> None:
    (hedef / "goruntuler").mkdir(parents=True, exist_ok=True)
    (hedef / "etiketler").mkdir(parents=True, exist_ok=True)
    (hedef / "siniflar.txt").write_text("kafa\n", encoding="utf-8")
    mevcut = sorted((hedef / "goruntuler").glob("ornek_*.jpg"))
    no = len(mevcut) + 1
    kayit = hedef / ".kaynaklar.txt"   # aynı dosyayı iki kez eklememek için (repoya eklemeyin)
    eklenmis = set(kayit.read_text(encoding="utf-8").splitlines()) if kayit.is_file() else set()
    for yol in sorted(p for p in kaynak.iterdir() if p.suffix.lower() in UZANTILAR):
        if yol.name in eklenmis:
            continue
        g = cv2.imread(str(yol))
        if g is None:
            continue
        olcek = min(1.0, en_uzun / max(g.shape[:2]))
        if olcek < 1.0:
            g = cv2.resize(g, None, fx=olcek, fy=olcek, interpolation=cv2.INTER_AREA)
        cv2.imwrite(str(hedef / "goruntuler" / f"ornek_{no:03d}.jpg"), g, [cv2.IMWRITE_JPEG_QUALITY, 92])
        with open(kayit, "a", encoding="utf-8") as f:
            f.write(yol.name + "\n")
        no += 1
    print(f"{no - 1} görüntü hazır: {hedef / 'goruntuler'}")


class Etiketleyici:
    def __init__(self, goruntu):
        self.goruntu = goruntu
        self.kafalar = []        # [(x0, y0, x1, y1, tx, ty)]
        self.kutu = None         # çizilen kutu
        self.bas = None
        self.imlec = (0, 0)

    def fare(self, olay, x, y, bayrak, _):
        self.imlec = (x, y)
        if self.kutu is None:
            if olay == cv2.EVENT_LBUTTONDOWN:
                self.bas = (x, y)
            elif olay == cv2.EVENT_LBUTTONUP and self.bas:
                x0, y0 = self.bas
                if abs(x - x0) > 5 and abs(y - y0) > 5:
                    self.kutu = (min(x0, x), min(y0, y), max(x0, x), max(y0, y))
                self.bas = None
        elif olay == cv2.EVENT_LBUTTONDOWN:
            self.kafalar.append((*self.kutu, x, y))
            self.kutu = None

    def ciz(self):
        g = self.goruntu.copy()
        for x0, y0, x1, y1, tx, ty in self.kafalar:
            cv2.rectangle(g, (x0, y0), (x1, y1), (0, 200, 0), 2)
            cv2.drawMarker(g, (tx, ty), (0, 0, 255), cv2.MARKER_CROSS, 20, 2)
        if self.bas:
            cv2.rectangle(g, self.bas, self.imlec, (0, 255, 255), 1)
        if self.kutu:
            cv2.rectangle(g, self.kutu[:2], self.kutu[2:], (0, 255, 255), 2)
        ipucu = "kafa tepesine tiklayin" if self.kutu else "kafa kutusunu cizin | n: kaydet  u: geri  s: atla  q: cik"
        cv2.putText(g, ipucu, (8, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)
        return g


def etiketle(hedef: Path) -> None:
    goruntuler = sorted((hedef / "goruntuler").glob("*.jpg"))
    pencere = "etiketle"
    cv2.namedWindow(pencere, cv2.WINDOW_NORMAL)
    for yol in goruntuler:
        etiket = hedef / "etiketler" / (yol.stem + ".txt")
        if etiket.exists():
            continue
        g = cv2.imread(str(yol))
        h, w = g.shape[:2]
        e = Etiketleyici(g)
        cv2.setMouseCallback(pencere, e.fare)
        cv2.setWindowTitle(pencere, yol.name)
        while True:
            cv2.imshow(pencere, e.ciz())
            tus = cv2.waitKey(20) & 0xFF
            if tus in (ord("n"), ord(" ")):
                satirlar = [f"0 {(x0 + x1) / 2 / w:.5f} {(y0 + y1) / 2 / h:.5f} {(x1 - x0) / w:.5f} "
                            f"{(y1 - y0) / h:.5f} {tx / w:.5f} {ty / h:.5f}"
                            for x0, y0, x1, y1, tx, ty in e.kafalar]
                etiket.write_text("".join(s + "\n" for s in satirlar), encoding="utf-8")
                break
            if tus == ord("u") and e.kafalar:
                e.kafalar.pop()
            if tus == ord("s"):
                yol.unlink()
                break
            if tus == ord("q"):
                cv2.destroyAllWindows()
                return
    cv2.destroyAllWindows()
    print("Etiketleme bitti.")


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--kaynak", type=Path, help="ham görüntüler (verilmezse yalnızca etiketleme yapılır)")
    a.add_argument("--hedef", type=Path, default=Path("test-seti"))
    a.add_argument("--en-uzun", type=int, default=1280)
    a = a.parse_args()
    if a.kaynak:
        hazirla(a.kaynak, a.hedef, a.en_uzun)
    etiketle(a.hedef)


if __name__ == "__main__":
    main()
