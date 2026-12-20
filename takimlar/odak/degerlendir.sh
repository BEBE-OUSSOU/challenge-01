#!/usr/bin/env bash
# Değerlendirme betiği: olcum/calistir.py bu dosyayı takım klasöründe, internet bağlantısı olmadan
# çalıştırır. Modeli test-seti/ ile çalıştırıp $CIKTI_DIZINI/sonuc.json dosyasını yazar.
#
# Tanımlı ortam değişkenleri (olcum/README.md):
#   TAKIM_DIZINI   takım klasörünün çalışma kopyası (betik bu klasörde başlar)
#   TEST_SETI      test-seti/ klasörünün yolu
#   CIKTI_DIZINI   sonuçların yazılacağı klasör
#
# model/tidl/<model>/ altında derlenmiş TIDL dosyaları varsa modeller hızlandırıcıda, yoksa
# CPU'da çalışır (src/cikarim.py). Hangisinin kullanıldığı $CIKTI_DIZINI/modeller.txt'ye yazılır.
set -euo pipefail

TAKIM_DIZINI="${TAKIM_DIZINI:-$(cd "$(dirname "$0")" && pwd)}"
TEST_SETI="${TEST_SETI:-$TAKIM_DIZINI/test-seti}"
CIKTI_DIZINI="${CIKTI_DIZINI:-$TAKIM_DIZINI/cikti}"
mkdir -p "$CIKTI_DIZINI"

python3 - <<'PY'
import sys
import cv2, numpy, onnxruntime
print(f"python {sys.version.split()[0]} | numpy {numpy.__version__} | opencv {cv2.__version__} | "
      f"onnxruntime {onnxruntime.__version__} {onnxruntime.get_available_providers()}")
PY

python3 "$TAKIM_DIZINI/src/degerlendir.py" \
    --test-seti "$TEST_SETI" \
    --sonuc "$CIKTI_DIZINI/sonuc.json" \
    --menzil uzak
