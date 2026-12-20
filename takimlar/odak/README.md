# Odak — Turuncu top için kadraj asistanı
## Problem ve kullanım senaryosu
Masa üstü antrenmanda turuncu topu kadrajda tutmak için operatöre yön gösterir. Görüntü karttan çıkmaz.
## Donanım düzeneği
T3-GEM-O1, USB UVC kamera ve pan-tilt platformu. Operatör yönlendirmesi kullanılır. Servo komutu gönderilmez.
## Kurulum ve çalıştırma
Referans Minimal v2026.1 ve Edge AI 11.0 ortamında takım klasöründe:

    python3 -m pip install -r requirements.txt
    python3 src/odak.py 0

Son sayı video aygıtı numarasıdır. Turuncu topu kameranın önünde hareket ettirin. Pozitif dx sağa, pozitif dy aşağıya karşılık gelir. Ctrl+C ile durdurun.
## Model
training/fit.py ile CPU üzerinde 2000 sentetik turuncu HSV örneğinden ortalama ve standart sapma hesaplanır. model/renk.npy bu parametreleri içerir. Her kanalda 2,4 standart sapma içinde kalan piksellerden yuvarlak bölgeler seçilir. Tüm işlem CPU'dadır. Benzer renkte yuvarlak nesneler yanlış alarm oluşturabilir.
Test için ayrı üretilen 40 sentetik 320×240 JPEG görüntünün 30'unda top vardır. merkez.json piksel merkezlerini veya hedef yoksa null değerini içerir. Merkez@16px, 16 piksel içinde bulunan merkezlerin ve doğru boş karelerin toplam karelere oranıdır. Bu tolerans yatay kadrajın yüzde beşidir.
## Sonuçlar
Yerel sentetik denemede 40/40. Gerçek ortam başarısı ve O1 ölçümleri henüz doğrulanmadı.
## Demo videosu
YouTube bağlantısı çekimden sonra eklenecek.
## Bu yarışmadaki katkı
Kadraj yönlendirmesi ve çevrimdışı değerlendirme bu yarışma için hazırlandı.
## Kullanılan yapay zekâ araçları
OpenAI Codex ile kod, sentetik veri ve dokümantasyon hazırlandı.
## Takım ve lisans
Geçici takım adı Odak. Kaptan, üyeler ve danışman bilgileri teslim öncesi eklenecek.
Kod ve sentetik veriler MIT. NumPy BSD-3-Clause, OpenCV Apache-2.0. Harici model kullanılmadı.

## ESP32-CAM seçeneği
Kamerayı hareketli platforma sabitleyin. CameraWebServer örneğinde kart modelini seçin ve yerel ağ bilgilerini ayarlayın. SD kart gerekmez. Yüz tanıma gibi işlemleri açmayın. O1 ile kamerayı aynı yerel ağa bağlayın. Kamera adresini değiştirerek çalıştırın:

    python3 src/odak.py http://192.168.1.50:81/stream

ESP32 yalnızca JPEG görüntü sağlar. Hedef tespiti O1 üzerinde yapılır. Ağ parolasını repoya koymayın.

## SSH üzerinden canlı önizleme
USB kamerayı O1'e takın. Bilgisayarda FFmpeg kurulu olmalıdır. Kartın IP adresini ve gerekiyorsa kamera numarasını değiştirin.

    ssh -T gemstone@192.168.1.50 'cd ~/odak && python3 src/odak.py 0 --preview' | ffplay -loglevel error -f mjpeg -framedrop -i -

Beyaz artı kadraj merkezini, yeşil halka hedefi gösterir. Bağımsız kullanım için kartta önizleme olmadan çalıştırın.
