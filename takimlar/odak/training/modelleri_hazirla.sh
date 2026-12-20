#!/usr/bin/env bash
# model/ altındaki ONNX modellerini sıfırdan üretir (bilgisayarda, x86_64 Linux, Python 3.11).
# Model eğitilmez: MediaPipe'ın hazır yüz modelleri (Apache-2.0) PyPI'deki paketlerden alınır,
# ONNX'e dönüştürülür ve TIDL için düzenlenir. Sonuçların özetleri model/SHA256SUMS'dadır.
#
#   bash training/modelleri_hazirla.sh
set -euo pipefail
cd "$(dirname "$0")/.."
IS=$(mktemp -d)
trap 'rm -rf "$IS"' EXIT

python3.11 -m venv "$IS/venv"
# shellcheck disable=SC1091
source "$IS/venv/bin/activate"
pip install -q "tensorflow-cpu==2.15.1" "tf2onnx==1.16.1" "onnx==1.15.0" "onnxruntime==1.17.3" "numpy==1.26.4" "protobuf==3.20.3"

# 1) Orijinal TFLite modellerini PyPI paketlerinden çıkar
pip download -q --no-deps --only-binary=:all: --platform macosx_12_0_arm64 --python-version 3.10 \
    -d "$IS/paket" "mediapipe-silicon==0.9.2.1"
pip download -q --no-deps -d "$IS/paket" "face-detection-tflite==0.6.0"
mkdir -p "$IS/tflite"
python - "$IS" <<'PY'
import sys, zipfile, glob
is_ = sys.argv[1]
mp = zipfile.ZipFile(glob.glob(f"{is_}/paket/mediapipe_silicon-*.whl")[0])
fd = zipfile.ZipFile(glob.glob(f"{is_}/paket/face_detection_tflite-*.whl")[0])
for arsiv, ic, ad in [
    (mp, "mediapipe/modules/face_landmark/face_landmark.tflite", "face_landmark.tflite"),
    (mp, "mediapipe/modules/face_detection/face_detection_short_range.tflite", "face_detection_short_range.tflite"),
    (fd, "fdlite/data/face_detection_full_range.tflite", "face_detection_full_range.tflite"),
]:
    open(f"{is_}/tflite/{ad}", "wb").write(arsiv.read(ic))
    print("çıkarıldı:", ad)
PY

# 2) TFLite -> ONNX (opset 11, NCHW giriş)
python -m tf2onnx.convert --tflite "$IS/tflite/face_detection_full_range.tflite"  --output "$IS/uzak.onnx" --opset 11 --inputs-as-nchw input
python -m tf2onnx.convert --tflite "$IS/tflite/face_detection_short_range.tflite" --output "$IS/kisa.onnx" --opset 11 --inputs-as-nchw input
python -m tf2onnx.convert --tflite "$IS/tflite/face_landmark.tflite"              --output "$IS/agi.onnx"  --opset 11 --inputs-as-nchw input_1

# 3) TIDL için düzenle (kanal Pad -> 1x1 Conv, tespit kafasını kes)
python training/onnx_duzenle.py "$IS/uzak.onnx" model/yuz_tespit_uzak.onnx --kafa-kes
python training/onnx_duzenle.py "$IS/kisa.onnx" model/yuz_tespit_kisa.onnx --kafa-kes
python training/onnx_duzenle.py "$IS/agi.onnx"  model/yuz_agi.onnx

# 4) Orijinal TFLite ile karşılaştır
python training/onnx_dogrula.py "$IS/tflite" model
(cd model && sha256sum ./*.onnx | tee SHA256SUMS)
