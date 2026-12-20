# model/

| Dosya | Model | Giriş | Çıkış |
|---|---|---|---|
| `yuz_tespit_uzak.onnx` | MediaPipe BlazeFace, uzak menzil (~5 m) | 1×3×192×192, RGB, [-1, 1] | `reg_48` (1×16×48×48), `cls_48` (1×1×48×48) |
| `yuz_tespit_kisa.onnx` | MediaPipe BlazeFace, kısa menzil (~2 m) | 1×3×128×128, RGB, [-1, 1] | `reg_16`, `reg_8`, `cls_16`, `cls_8` |
| `yuz_agi.onnx` | MediaPipe Face Mesh, 468 nokta | 1×3×192×192, RGB, [0, 1] | 1×1×1×1404 nokta (x, y, z), 1×1×1×1 yüz varlık skoru |

Lisans: Apache-2.0 (Google MediaPipe). Üretimi: `training/modelleri_hazirla.sh`; özetler `SHA256SUMS`'ta.

`tidl/<model-adi>/` klasörleri (varsa) `training/tidl_derle.py` ile üretilmiş TIDL dosyalarıdır; kartta bulunduklarında modeller hızlandırıcıda çalışır.
