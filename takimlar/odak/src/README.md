# src/

Kart üzerinde çalışan uygulama ve çıkarım kodu. Yalnızca numpy, OpenCV ve onnxruntime kullanır (referans ortamda hazır gelir); Arduino için pyserial.

| Dosya | İçerik |
|---|---|
| `uygulama.py` | Canlı uygulama: kamera → hedef noktası (alnın üst ortası) → nişangâh → yaw/pitch → Arduino; MJPEG yayını |
| `hud.py` | Takip HUD'u: AZ/EL şeritleri, takip kapısı, ARAMA/TAKIP/KILIT durumu, güven, tahmini mesafe, FPS, gecikme, hızlandırıcı |
| `degerlendir.py` | `test-seti/` üzerinde PCK@0.1 ve hız ölçümü, `sonuc.json` yazar (`degerlendir.sh` çağırır) |
| `kafa_tepesi.py` | Boru hattı: yüz tespiti + yüz ağı + takip + hedef noktası geometrisi |
| `yuz_tespit.py` | BlazeFace ön işleme, çapa çözümleme, ağırlıklı NMS |
| `yuz_agi.py` | FaceMesh için döndürülmüş kırpma bölgesi (ROI), afin kırpma, nokta dönüşümü |
| `cikarim.py` | ONNX Runtime oturumu: TIDL dosyaları varsa `TIDLExecutionProvider`, yoksa CPU |
| `kamera.py` | USB/V4L2, IMX219 (GStreamer), ESP32-CAM (MJPEG) ve video dosyası kaynakları |
| `seri.py` | Arduino ile satır tabanlı seri protokol |
| `yayin.py` | Tarayıcıda izlemek için MJPEG sunucusu (`http://<kart-ip>:8080`) |
| `arduino/` | Arduino yazılımı: komutları servolara uygular, açıları sınırlar (docs/README.md'deki protokol) |
