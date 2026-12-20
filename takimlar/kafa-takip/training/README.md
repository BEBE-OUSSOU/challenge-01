# training/

Bu projede model **eğitilmedi**; Google MediaPipe'ın önceden eğitilmiş yüz modelleri (Apache-2.0) dönüştürülüp kart için hazırlandı. Betiklerin hepsi bilgisayarda (x86_64 Linux) çalışır.

| Betik | İş |
|---|---|
| `modelleri_hazirla.sh` | TFLite modellerini PyPI paketlerinden alır, `tf2onnx` ile ONNX'e çevirir, `onnx_duzenle.py` ile TIDL'e uygun hale getirir, `onnx_dogrula.py` ile orijinaliyle karşılaştırır ve `model/SHA256SUMS`'u yazar. Python 3.11 gerekir. |
| `onnx_duzenle.py` | Kanal boyutundaki `Pad` → eşdeğer 1×1 `Conv`; tespit modelinin sondaki `Transpose/Reshape/Concat` katmanlarını keser. |
| `onnx_dogrula.py` | ONNX ile TFLite çıktılarını rastgele girdilerle karşılaştırır (en büyük fark ~2·10⁻⁴). |
| `tidl_derle.py` | TI edgeai-tidl-tools (11_00, `SOC=am67a`) ile modelleri TIDL hızlandırıcısı için derler; çıktı `model/tidl/`. Kurulum adımları dosyanın başındadır. |
| `test_seti_etiketle.py` | Görüntüleri test seti adlarıyla kopyalar (EXIF'siz, en fazla 1280 px) ve kafa kutusu + kafa tepesi noktasını fareyle etiketler. |

```bash
bash training/modelleri_hazirla.sh
python training/test_seti_etiketle.py --kaynak ~/sfhq_secilenler --hedef test-seti --sayi 80
python training/tidl_derle.py --kalibrasyon ~/kalibrasyon_yuzleri   # TI araçları kurulu olmalı
```
