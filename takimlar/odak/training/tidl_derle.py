#!/usr/bin/env python3
"""ONNX modellerini T3 Gemstone O1'in C7x/MMA hızlandırıcısı (TIDL) için derler.

Bilgisayarda (x86_64 Ubuntu 22.04) TI edgeai-tidl-tools ile çalışır; kartta çalışmaz.
Kurulum (bir kez):
  git clone -b 11_00_08_00 https://github.com/TexasInstruments/edgeai-tidl-tools.git
  cd edgeai-tidl-tools && export SOC=am67a && source ./setup.sh
  export TIDL_TOOLS_PATH=$(pwd)/tidl_tools
  export LD_LIBRARY_PATH=$TIDL_TOOLS_PATH:$LD_LIBRARY_PATH
(Etiket, karttaki Edge AI SDK sürümüyle (11.0) aynı ana sürümden olmalıdır.)

Kullanım (takım klasöründen):
  python training/tidl_derle.py --kalibrasyon <yüz görüntüleri klasörü>
Çıktı: model/tidl/yuz_tespit_uzak/, model/tidl/yuz_agi/ (kartta src/cikarim.py bunları kendiliğinden kullanır).

Kalibrasyon görüntüleri test-seti/ dışından olmalıdır (ör. sentetik yüzlerden ayrı bir küme).
"""
from __future__ import annotations

import argparse
import os
import shutil
import sys
from pathlib import Path

import cv2
import numpy as np
import onnxruntime as ort

KLASOR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KLASOR / "src"))
from yuz_agi import GIRIS as AGI_GIRIS, _cikti_goruntu_matrisi, roi_tespitten  # noqa: E402


def tidl_secenekleri(artifacts: Path, bit: int, kare_sayisi: int) -> dict:
    return {
        "tidl_tools_path": os.environ["TIDL_TOOLS_PATH"],
        "artifacts_folder": str(artifacts),
        "tensor_bits": bit,
        "accuracy_level": 1,
        "debug_level": 0,
        "advanced_options:calibration_frames": kare_sayisi,
        "advanced_options:calibration_iterations": 5,
        "advanced_options:add_data_convert_ops": 3,   # giriş/çıkış float32 kalsın
    }


def derle(model: Path, ad: str, girdiler: list[np.ndarray], bit: int) -> None:
    artifacts = KLASOR / "model" / "tidl" / ad
    shutil.rmtree(artifacts, ignore_errors=True)
    artifacts.mkdir(parents=True)
    so = ort.SessionOptions()
    so.graph_optimization_level = ort.GraphOptimizationLevel.ORT_DISABLE_ALL
    oturum = ort.InferenceSession(str(model), sess_options=so,
                                  providers=["TIDLCompilationProvider", "CPUExecutionProvider"],
                                  provider_options=[tidl_secenekleri(artifacts, bit, len(girdiler)), {}])
    giris = oturum.get_inputs()[0].name
    for x in girdiler:   # kalibrasyon: TIDL nicemleme aralıklarını bu girdilerden öğrenir
        oturum.run(None, {giris: x})
    print(f"{ad}: {len(girdiler)} kalibrasyon girdisi, {bit} bit -> {artifacts}")


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--kalibrasyon", type=Path, required=True, help="yüz içeren görüntüler klasörü")
    a.add_argument("--kare", type=int, default=20, help="kalibrasyon girdisi sayısı")
    a.add_argument("--tespit-bit", type=int, default=8, choices=[8, 16])
    a.add_argument("--agi-bit", type=int, default=16, choices=[8, 16],
                   help="yüz ağı nokta hassasiyeti için 16 bit önerilir")
    a = a.parse_args()
    if "TIDL_TOOLS_PATH" not in os.environ:
        sys.exit("TIDL_TOOLS_PATH tanımlı değil; dosyanın başındaki kurulum adımlarına bakın")

    from yuz_tespit import YuzTespit
    from cikarim import OnnxModel
    yollar = sorted(p for p in a.kalibrasyon.iterdir() if p.suffix.lower() in (".jpg", ".jpeg", ".png"))
    goruntuler = [cv2.imread(str(p)) for p in yollar[: a.kare]]
    if not goruntuler:
        sys.exit("kalibrasyon klasöründe görüntü yok")

    # 1) Yüz tespiti: letterbox'lanmış tam kareler
    tespit = YuzTespit(OnnxModel(KLASOR / "model" / "yuz_tespit_uzak.onnx", hizlandirici="cpu"))
    tespit_girdileri = [tespit.on_isle(g)[0].astype(np.float32) for g in goruntuler]
    # 2) Yüz ağı: tespit edilen yüzlerden kırpılmış 192x192 parçalar (CPU modeliyle bulunur)
    agi_girdileri = []
    for g in goruntuler:
        h, w = g.shape[:2]
        for yuz in tespit.tespit(g)[:1]:
            m = _cikti_goruntu_matrisi(roi_tespitten(yuz.kutu, yuz.noktalar, w, h))
            k = cv2.warpAffine(g, cv2.invertAffineTransform(m), (AGI_GIRIS, AGI_GIRIS))
            rgb = cv2.cvtColor(k, cv2.COLOR_BGR2RGB).astype(np.float32) / 255.0
            agi_girdileri.append(rgb.transpose(2, 0, 1)[None])
    if not agi_girdileri:
        sys.exit("kalibrasyon görüntülerinde yüz bulunamadı")

    derle(KLASOR / "model" / "yuz_tespit_uzak.onnx", "yuz_tespit_uzak", tespit_girdileri, a.tespit_bit)
    derle(KLASOR / "model" / "yuz_agi.onnx", "yuz_agi", agi_girdileri, a.agi_bit)
    print("Tamam. model/tidl/ klasörünü repoya ekleyin; kartta TIDL kendiliğinden kullanılır.")


if __name__ == "__main__":
    main()
