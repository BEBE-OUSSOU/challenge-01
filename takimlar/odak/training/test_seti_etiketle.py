#!/usr/bin/env python3
"""test-seti/ hazırlama ve etiketleme aracı (bilgisayarda, ekranlı).

1) Görüntüleri test seti adlandırma kuralına göre kopyalar (ornek_001.jpg ...), en uzun kenarı
   1280 piksele indirir ve EXIF/konum bilgisini atar (görüntü yeniden kodlanır).
2) Her görüntüde:
     - fareyle kafanın tamamını içine alan kutuyu çizin (kafatasının üstünden çeneye, kulaktan kulağa;
       kabarık/dik saç kutuya katılmaz),
     - sonra TEK tıklamayla hedef noktasını işaretleyin: alnın üst ortası, yüzün orta çizgisinde,
       saç çizgisinin hemen altı: kaydedilir ve sonraki görüntü açılır.
   Kutuyu çizdikten sonraki ilk tıklama tepe noktası sayılır; kutuyu yeniden çizmek için önce u.
   Tuşlar: u = kutuyu/son kafayı geri al, b = önceki görüntüye dön (yeniden etiketle),
           s = görüntüyü atla (kafanın üstü kesikse; test setinden silinir),
           q = çık (kaydedilenler kalır; tekrar çalıştırınca kaldığı yerden devam eder).
   --cok-kafa ile birden çok kafalı görüntülerde otomatik geçiş kapanır; n / boşluk ile kaydedilir.
   --sayi 80 ile 80 görüntü etiketlenince durur; etiketlenmeyen görüntüleri kendiniz silin.
Etiket satırı: "0 cx cy w h tx ty" (kafa kutusu + hedef noktası, hepsi 0..1). Yüzü olmayan görüntü boş etiketle kaydedilir.

Kullanım (takım klasöründen):
  python training/test_seti_etiketle.py --kaynak <ham görüntüler> --hedef test-seti --sayi 80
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
        ipucu = ("alnin ust ortasina tiklayin  (u: kutuyu sil)" if self.kutu
                 else "kafa kutusunu cizin | s: atla  b: onceki  q: cik")
        cv2.putText(g, ipucu, (8, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)
        return g


def _kaydet(etiket: Path, kafalar, w: int, h: int) -> None:
    satirlar = [f"0 {(x0 + x1) / 2 / w:.5f} {(y0 + y1) / 2 / h:.5f} {(x1 - x0) / w:.5f} "
                f"{(y1 - y0) / h:.5f} {tx / w:.5f} {ty / h:.5f}"
                for x0, y0, x1, y1, tx, ty in kafalar]
    etiket.write_text("".join(s + "\n" for s in satirlar), encoding="utf-8")


def etiketle(hedef: Path, cok_kafa: bool, hedef_sayi: int) -> None:
    pencere = "etiketle"
    cv2.namedWindow(pencere, cv2.WINDOW_NORMAL)
    gecmis = []   # bu oturumda etiketlenenler (b ile geri dönmek için)
    while True:
        goruntuler = sorted((hedef / "goruntuler").glob("*.jpg"))
        bitti = [g for g in goruntuler if (hedef / "etiketler" / (g.stem + ".txt")).exists()]
        if hedef_sayi and len(bitti) >= hedef_sayi:
            # Hedefe ulaşıldı: etiketsiz kopyaları test setinden çıkar (kaynak klasördekiler durur)
            for g in goruntuler:
                if g not in bitti:
                    g.unlink()
            print(f"{len(bitti)} görüntü etiketlendi; hedefe ulaşıldı, etiketsiz kopyalar silindi.")
            break
        sira = [g for g in goruntuler if g not in bitti]
        if not sira:
            print("Tüm görüntüler etiketlendi.")
            break
        yol = sira[0]
        etiket = hedef / "etiketler" / (yol.stem + ".txt")
        g = cv2.imread(str(yol))
        h, w = g.shape[:2]
        e = Etiketleyici(g)
        cv2.setMouseCallback(pencere, e.fare)
        cv2.setWindowTitle(pencere, f"{yol.name}  ({len(bitti)} etiketli)")
        cikis = False
        while True:
            cv2.imshow(pencere, e.ciz())
            tus = cv2.waitKey(20) & 0xFF
            # Tek kafa modu: tepe noktası tıklanınca kaydet ve sonraki görüntüye geç
            if not cok_kafa and e.kafalar:
                cv2.imshow(pencere, e.ciz())
                cv2.waitKey(150)
                _kaydet(etiket, e.kafalar, w, h)
                gecmis.append(etiket)
                break
            if tus in (ord("n"), ord(" ")):
                _kaydet(etiket, e.kafalar, w, h)
                gecmis.append(etiket)
                break
            if tus == ord("u"):
                if e.kutu is not None:
                    e.kutu = None
                elif e.kafalar:
                    e.kafalar.pop()
            if tus == ord("b") and gecmis:      # önceki görüntüyü yeniden etiketle
                gecmis.pop().unlink(missing_ok=True)
                break
            if tus == ord("s"):                 # kafanın üstü kesik / uygun değil: test setinden çıkar
                yol.unlink()
                break
            if tus == ord("q"):
                cikis = True
                break
        if cikis:
            break
    cv2.destroyAllWindows()
    etiketsiz = [g.name for g in (hedef / "goruntuler").glob("*.jpg")
                 if not (hedef / "etiketler" / (g.stem + ".txt")).exists()]
    print(f"Etiketli: {len(list((hedef / 'etiketler').glob('*.txt')))}, etiketsiz: {len(etiketsiz)}")
    if etiketsiz:
        print("Etiketsiz görüntüler kafasız sayılır. Devam etmek için komutu yeniden çalıştırın "
              "ya da bu görüntüleri test-seti/goruntuler/ klasöründen silin.")


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--kaynak", type=Path, help="ham görüntüler (verilmezse yalnızca etiketleme yapılır)")
    a.add_argument("--hedef", type=Path, default=Path("test-seti"))
    a.add_argument("--en-uzun", type=int, default=1280)
    a.add_argument("--cok-kafa", action="store_true",
                   help="bir görüntüde birden çok kafa varsa: otomatik geçme, n ile kaydet")
    a.add_argument("--sayi", type=int, default=0, help="bu kadar görüntü etiketlenince dur (0: hepsi)")
    a = a.parse_args()
    if a.kaynak:
        hazirla(a.kaynak, a.hedef, a.en_uzun)
    etiketle(a.hedef, a.cok_kafa, a.sayi)


if __name__ == "__main__":
    main()
