# Kafa Takip Eden Pan/Tilt Robot

T3 Gemstone O1, kameradan gelen görüntüde insan kafasının ön üst noktasını (alnın üst ortası) yapay zekâ ile bulur, üstüne bir nişangâh çizer ve 2 serbestlik dereceli (yaw/pitch) bir robotu bu noktaya kilitler.

## Problem ve kullanım senaryosu

Bir kameranın ya da bir aracın (ışık, mikrofon, sensör) bir kişinin kafasına doğru yönelmesi gereken uygulamalarda (sahne takibi, görüntülü görüşme kamerası, insan–robot etkileşimi, erişilebilirlik cihazları) hedef nokta yüz kutusunun merkezi değil, kafa üzerinde sabit bir noktadır. Bu projede hedef, kafa döndüğünde ya da yana eğildiğinde de yüzün orta çizgisinde kalan alnın üst ortasıdır; 468 noktalı yüz ağından doğrudan alınır.

Çıkarımın kartta (uçta) yapılmasının gerekçeleri:

- **Gecikme:** Robot kapalı döngüde çalışır; her karede hesaplanan açı hatası hemen servolara gider. Buluta gidip gelen bir görüntü, döngüyü yavaşlatır ve salınıma yol açar.
- **Gizlilik:** Yüz görüntüsü kişisel veridir. Kartta işlendiğinde görüntü cihazdan çıkmaz; dışarıya yalnızca iki açı (yaw, pitch) gider.
- **Bağımsızlık:** Kurulumdan sonra internet gerekmez; robot sahada, ağ olmadan çalışır.

## Donanım düzeneği

| Parça | Bağlantı |
|---|---|
| T3 Gemstone O1 (T3 Gemstone OS Minimal v2026.1, t3-gem-o1-edgeai 11.0) | — |
| Kamera: USB kamera (UVC), IMX219 MIPI CSI kamera ya da ESP32-CAM (Wi-Fi, MJPEG yayını) | USB / MIPI CSI / Wi-Fi |
| Arduino Uno/Nano (servo sürücü) | O1'e USB seri port (`/dev/ttyACM0`) |
| 2 adet servo (ör. SG90 / MG90S), pan/tilt mekanizması | Yaw sinyali D9, pitch sinyali D10 |
| Servolar için harici 5–6 V güç kaynağı | GND, Arduino GND'siyle ortak |

Kamera iki şekilde takılabilir: robotun üstünde (kapalı döngü, `--mod goreli`, varsayılan) ya da sabit (`--mod mutlak`). Bağlantı şeması ve ayrıntılar: [docs/README.md](docs/README.md).

![Düzenek](docs/duzenek.jpg)

## Kurulum ve çalıştırma

Referans ortam: T3 Gemstone OS Minimal v2026.1 (Ubuntu 22.04) + t3-gem-o1-edgeai 11.0.

Kurulum tamamlandıktan sonra uygulama internet bağlantısı olmadan çalışmalıdır.

```bash
# Kurulum (kartta; repo kök dizininde). Modeller repoda olduğundan indirme gerekmez.
sudo apt update && sudo apt install -y t3-gem-o1-edgeai git python3-pip
git clone https://github.com/<kullanici-adi>/<fork-adi>.git && cd <fork-adi>
sudo pip3 install -r takimlar/odak/requirements.txt

# Arduino: servo yazılımını (src/arduino/) Arduino IDE ile yükleyin; protokol docs/README.md içindedir.

# Uygulamayı çalıştırma (TIDL hızlandırıcısı root ister); görüntü: http://<kart-ip>:8080
sudo su
source /opt/t3-edgeai-env
cd takimlar/odak
python3 src/uygulama.py --kamera 0 --seri /dev/ttyACM0                 # USB kamera
python3 src/uygulama.py --kamera imx219 --seri /dev/ttyACM0            # MIPI CSI kamera
python3 src/uygulama.py --kamera http://192.168.4.1:81/stream --hfov 66 --vfov 50   # ESP32-CAM

# test-seti/ ile değerlendirme (repo kök dizininden; degerlendir.sh'ı çalıştırır)
sudo python3 olcum/calistir.py --takim odak
```

Ekranda bir takip HUD'u (`src/hud.py`) gösterilir: üstte AZ (yaw), sağda EL (pitch) şeridi, yüz çevresinde köşe parantezli takip kapısı ve hedefte nişangâh; durum ARAMA (hedef yok), TAKIP (hedef var) ya da KILIT (açı hatası ölü bölgenin içinde) olarak renkle gösterilir. Kenarlarda güven, tahmini mesafe (ortalama 14 cm yüz genişliğinden), kilit süresi, FPS, gecikme ve modellerin hızlandırıcıda mı CPU'da mı çalıştığı canlı olarak yazılır. HUD'un çizimi geliştirme bilgisayarında kare başına yaklaşık 2,5 ms sürer.

Sık kullanılan ayarlar (`python3 src/uygulama.py --help`):

| Seçenek | Anlamı |
|---|---|
| `--menzil uzak/kisa` | Yüz tespit modeli: ~5 m'ye kadar (varsayılan) ya da ~2 m'ye kadar (daha hızlı) |
| `--ofset 0` | Hedefi kafa ekseni boyunca kaydırır (yüz uzunluğu oranı): 0 = alnın üst ortası (varsayılan), 0.3 = kafatasının üstü, -0.15 = alnın ortası |
| `--hfov`, `--vfov` | Kameranın görüş açıları; açı hesabı bunlara göre yapılır |
| `--mod goreli/mutlak` | Kamera robotun üstündeyse `goreli`, sabitse `mutlak` |
| `--kazanc`, `--olu-bolge`, `--azami-adim` | Göreli moddaki P denetleyicisi: kazanç, ölü bölge (°), kare başına en büyük adım (°) |
| `--ters-yaw`, `--ters-pitch` | Servo ters takılıysa yönü çevirir |
| `--hizlandirici otomatik/tidl/cpu` | `otomatik`: TIDL dosyaları varsa hızlandırıcı, yoksa CPU |
| `--goster`, `--ayna` | Ekranlı bilgisayarda pencere aç, görüntüyü aynala |
| `--sade` | HUD yerine yalnızca nişangâh ve tek satır bilgi |

Aynı kod dizüstü bilgisayarda da çalışır (geliştirme ve deneme için): `pip install onnxruntime opencv-python numpy pyserial` ve ardından `python src/uygulama.py --kamera 0 --goster --ayna --seri COM5`.

## Model

- **Mimari:** İki aşamalı boru hattı.
  1. *Yüz tespiti:* MediaPipe BlazeFace uzak menzil (192×192 giriş, 2304 çapa, ~5 m'ye kadar); isteğe bağlı kısa menzil (128×128, 896 çapa).
  2. *Yüz ağı:* MediaPipe FaceMesh (192×192 giriş, 468 nokta). Yüz bir kez bulunduktan sonraki karelerde tespit atlanır; kırpma bölgesi bir önceki karenin noktalarından hesaplanır (takip).
  3. *Hedef noktası:* yüz ağının 10. noktası (alnın üst ortası, yüzün orta çizgisinde). İstenirse `--ofset` ile nokta, 10. noktadan 152. noktaya (çene) uzanan kafa ekseni boyunca kaydırılabilir; varsayılan 0'dır, yani test setine göre ayarlanmış bir parametre yoktur. Yüz ağı güven vermezse yedek olarak tespit modelinin göz/ağız noktaları kullanılır.
- **Model biçimi:** ONNX (opset 11, NCHW, float32). MediaPipe'ın TFLite modellerinden `tf2onnx` ile dönüştürüldü; TIDL'e uygunluk için kanal boyutundaki `Pad` katmanları eşdeğer 1×1 `Conv` ile değiştirildi ve tespit modelinin sondaki `Transpose/Reshape/Concat` katmanları kesildi (bu işlemler numpy'da yapılır). Böylece graflar yalnızca `Conv, ReLU, PReLU, Add, MaxPool, Resize` katmanlarından oluşur. Dönüştürülmüş modellerin çıktısı orijinal TFLite modellerinden en fazla 2·10⁻⁴ farklıdır (`training/onnx_dogrula.py`).
- **Model dosyaları:** `model/yuz_tespit_uzak.onnx` (2,9 MB), `model/yuz_tespit_kisa.onnx` (0,6 MB), `model/yuz_agi.onnx` (2,5 MB); özetler `model/SHA256SUMS`'ta. Repo içinde olduklarından `indir.txt` kullanılmaz.
- **Görev türü:** Anahtar nokta tahmini (her kafa için bir nokta: alnın üst ortası). Test seti biçimi, nesne tespiti biçiminin (YOLO) bir nokta eklenmiş halidir ([test-seti/README.md](test-seti/README.md)).
- **Başarım metriği ve gerekçesi:** **PCK@0.1** (hedef noktası). Tahmin edilen nokta, etiketlenen noktaya kafa kutusu yüksekliğinin %10'undan daha yakınsa doğru sayılır; paydada tüm etiketli kafalar vardır, bulunamayan kafa yanlış sayılır. Robotun işi bir noktaya yönelmek olduğu için doğrudan nokta hatasını ölçen bir metrik seçildi; kafa yüksekliğine bölmek metriği uzaklıktan (görüntüdeki kafa boyutundan) bağımsız yapar. %10 eşiği, gerçek bir kafada yaklaşık 2–2,5 cm'ye karşılık gelir; bu, pan/tilt düzeneğinin nişan hassasiyeti için yeterlidir. Ek olarak PCK@0.05, PCK@0.2, ortalama normalize hata, tespit duyarlılığı/kesinliği, FPS ve gecikme raporlanır. PCK, insan poz tahmininde (PCKh) yaygın kullanılan bir metriktir.
- **Eğitim verisi:** Model eğitilmedi; Google'ın MediaPipe ekibinin yayımladığı, önceden eğitilmiş modeller kullanıldı (eğitim verileri için MediaPipe model kartlarına bakın: BlazeFace ve Face Mesh).
- **Test verisi:** `test-seti/` içinde, tamamı yapay zekâ ile üretilmiş (gerçek kişilere ait olmayan) yüz görüntüleri: SFHQ-T2I veri setinden (MIT lisansı) seçilip takım tarafından `training/test_seti_etiketle.py` ile elle etiketlendi. Her kafa için kafa kutusu ve hedef noktası (alnın üst ortası) elle işaretlendi (tanım: [test-seti/README.md](test-seti/README.md)). Kullanılan modeller bu görüntüleri hiç görmedi (modeller SFHQ-T2I'den önce yayımlandı ve takım ince ayar yapmadı), bu yüzden test verisi başarımda avantaj yaratmaz. 80 görüntü (1024×1024): Kaggle'da sabit tohumla (42) rastgele seçilen 150 görüntü sırayla açıldı; kafanın üstü kadraj dışında kalanlar atlandı, ilk 80 uygun görüntü etiketlendi. Rastgele seçim, kolay görüntülerin seçilmediğini göstermek içindir.
- **Eğitim süreci:** Eğitim ya da ince ayar yapılmadı. Modellerin hazırlanması (indirme, dönüştürme, TIDL düzenlemesi, doğrulama) `training/modelleri_hazirla.sh` ile bilgisayarda (x86_64 Linux, Python 3.11) tekrar üretilebilir.
- **Hızlandırıcıya derleme:** `training/tidl_derle.py`, TI edgeai-tidl-tools (11_00 sürümü, `SOC=am67a`) ile bilgisayarda çalışır; `TIDLCompilationProvider` ile yüz tespit modelini 8 bit, yüz ağını (nokta hassasiyeti için) 16 bit nicemler. Kalibrasyonda test setinden ayrı yüz görüntüleri kullanılır. Çıktılar `model/tidl/<model>/` altına yazılır ve `src/cikarim.py` bunları kartta kendiliğinden `TIDLExecutionProvider` ile kullanır; klasör yoksa aynı modeller CPU'da çalışır. Durum: **DOLDURUN** (derlendiyse "derlendi ve kartta denendi", derlenmediyse "bu teslimde modeller CPU'da çalışır").
- **Hızlandırıcıda / CPU'da çalışan kısım:** TIDL dosyaları varken iki modelin tüm katmanları (`Conv, ReLU, PReLU, Add, MaxPool, Resize`) C7x/MMA hızlandırıcısında çalışır. CPU'da (Cortex-A53) kalanlar: görüntü ön işleme (letterbox, afin kırpma), çapa çözümleme ve ağırlıklı NMS, ağ çıktısının görüntü koordinatına dönüşümü, hedef noktası geometrisi, açı hesabı, seri haberleşme ve MJPEG yayını. TIDL dosyaları yoksa modeller de CPU'da çalışır. Hangi sağlayıcının kullanıldığı ekrana ve değerlendirmede `modeller.txt`'ye yazılır.
- **Hazır model kullanıldıysa:** MediaPipe Face Detection (BlazeFace, kısa ve uzak menzil) ve MediaPipe Face Mesh, Google, Apache-2.0. TFLite dosyaları PyPI'deki `mediapipe-silicon==0.9.2.1` (MediaPipe'ın Apple Silicon derlemesi) ve `face-detection-tflite==0.6.0` paketlerinden alındı.

## Sonuçlar

`olcum/calistir.py` ile `test-seti/` üzerinde (80 görüntü, 80 kafa) elde edilen sonuçlar (`sonuc.json`):

| | T3 Gemstone O1 | Geliştirme bilgisayarı (x86, CPU) |
|---|---|---|
| PCK@0.1 (hedef noktası) | **DOLDURUN** | 0,9875 |
| PCK@0.05 / PCK@0.2 | **DOLDURUN** | 0,7375 / 1,0 |
| Ortalama normalize hata | **DOLDURUN** | 0,041 (kafa yüksekliği oranı) |
| Tespit duyarlılığı / kesinliği | **DOLDURUN** | 1,0 / 0,988 |
| FPS | **DOLDURUN** | 97,7 |
| Gecikme ortalama / p95 (ms) | **DOLDURUN** | 10,2 / 13,7 |

Doğruluk değerleri kartta da aynı çıkmalıdır (aynı model, aynı kod); hız kartın işlemcisine bağlıdır.

FPS ve gecikme, bir görüntü için tüm boru hattını (yüz tespiti + yüz ağı + son işleme) kapsar. Canlı uygulamada takip modu yüz tespitini atladığı için kare başına süre daha kısadır. Hızlandırıcılı ve yalnız CPU çalışma karşılaştırması: **DOLDURUN** (TIDL derlendiyse `--hizlandirici cpu` ile aynı ölçüm).

## Demo videosu

**DOLDURUN:** YouTube bağlantısı (liste dışı). Videoda kart, kamera, Arduino ve pan/tilt düzeneği görünür; robot, hareket eden bir kafayı kesintisiz takip eder ve ekranda alnın üst ortasındaki nişangâh izlenir. Şartname md. 8 gereği videoda tanınabilir gerçek kişi yüzü bulunmaz: hedef olarak sentetik bir yüzün baskısı ya da manken kafası kullanılır. Test setinde olmayan bir hedef kullanılarak test verisinin başarımda avantaj yaratmadığı gösterilir.

## Bu yarışmadaki katkı

Proje bu yarışma için geliştirilmiştir. Yapılanlar: MediaPipe yüz modellerinin ONNX'e dönüştürülmesi ve TIDL'e uygun hale getirilmesi, MediaPipe çalışma zamanı olmadan numpy/OpenCV ile yeniden yazılan ön/son işleme ve takip, hedef noktası geometrisi, nişangâh ve takip HUD'u, açı hesabı ve P denetleyicili servo sürüşü, Arduino yazılımı, MJPEG yayını, PCK tabanlı değerlendirme ve test seti etiketleme aracı.

## Kullanılan yapay zekâ araçları

Claude (Anthropic): kodun ve belgelerin ilk taslaklarının yazılmasında, model dönüştürme adımlarının hazırlanmasında ve hata ayıklamada kullanıldı. Takım tüm kodu kartta çalıştırarak denedi ve gerekli düzeltmeleri yaptı.

## Takım ve lisans

- **Takım:** odak
- **Takım Kaptanı:** **DOLDURUN** (GitHub kullanıcı adı)
- **Üyeler:** **DOLDURUN** (GitHub kullanıcı adları)
- **Danışman:** yok
- **Lisans:** Bu repodaki çalışmalar referans repodaki lisans koşullarına tabidir; [LICENSE](LICENSE) dosyasına bakın.
- **Üçüncü taraf model, veri seti ve kütüphaneler:**
  - MediaPipe Face Detection ve Face Mesh modelleri — Google, Apache-2.0 (https://github.com/google-ai-edge/mediapipe)
  - SFHQ-T2I sentetik yüz veri seti (test seti) — MIT (https://github.com/SelfishGene/SFHQ-T2I-dataset)
  - ONNX Runtime — MIT; OpenCV — Apache-2.0; NumPy — BSD-3-Clause; pyserial — BSD-3-Clause
  - Dönüştürme araçları (yalnızca bilgisayarda): tf2onnx — Apache-2.0, TensorFlow — Apache-2.0, ONNX — Apache-2.0; TI edgeai-tidl-tools — BSD-3-Clause
