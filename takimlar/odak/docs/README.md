# docs/

Düzenek fotoğrafını `duzenek.jpg` adıyla buraya koyun (ana README bu dosyayı gösterir). Fotoğrafta tanınabilir bir yüz bulunmamalıdır (şartname md. 8).

## Bağlantı şeması

```
 Kamera ──(USB / MIPI CSI / Wi-Fi)──> T3 Gemstone O1 ──(USB seri, 115200)──> Arduino
                                        │                                       │ D9  ──> yaw (pan) servosu
                                        │ http://<kart-ip>:8080                 │ D10 ──> pitch (tilt) servosu
                                        ▼                                       │ GND ──┐
                                   tarayıcıda izleme                             │       │
                                                       Harici 5–6 V ──> servo + uçları    │
                                                       Harici GND ─────────────────────┘ (ortak toprak)
```

## Seri protokol (O1 → Arduino)

| Komut | Anlamı |
|---|---|
| `D<yaw>,<pitch>` | Servoları bu kadar derece döndür (göreli; kamera robotun üstündeyken) |
| `A<yaw>,<pitch>` | Servoları merkez + bu açıya getir (mutlak; kamera sabitken) |
| `N` | Hedef yok, yerinde kal |
| `C` | Merkeze dön |

Arduino her komuta `OK <pan> <tilt>` ile yanıt verir. Arduino yazılımı `src/arduino/` altındadır; servoların mekanik sınırları orada tanımlanır.

## Ayar ipuçları

- Robot hedeften kaçıyorsa (ters yöne dönüyorsa) `--ters-yaw` ya da `--ters-pitch` ekleyin.
- Robot salınıyorsa `--kazanc` değerini düşürün (ör. 0.2) ya da `--olu-bolge`yi artırın.
- Açıların doğru olması için `--hfov/--vfov` kameranın gerçek görüş açıları olmalıdır (ESP32-CAM OV2640 için yaklaşık 66°/50°).
