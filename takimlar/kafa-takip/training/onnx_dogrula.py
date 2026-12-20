#!/usr/bin/env python3
"""Dönüştürülmüş ONNX modellerinin orijinal MediaPipe TFLite modelleriyle aynı çıktıyı verdiğini
rastgele girdilerle denetler (bilgisayarda, tensorflow ile).

Kullanım: python training/onnx_dogrula.py <tflite-klasoru> <onnx-klasoru>
"""
import sys
from pathlib import Path

import numpy as np
import onnxruntime as ort
import tensorflow as tf

ESLER = [
    ("face_detection_full_range.tflite", "yuz_tespit_uzak.onnx", (-1, 1)),
    ("face_detection_short_range.tflite", "yuz_tespit_kisa.onnx", (-1, 1)),
    ("face_landmark.tflite", "yuz_agi.onnx", (0, 1)),
]


def tflite_calistir(yol, x):
    it = tf.lite.Interpreter(model_path=str(yol))
    it.allocate_tensors()
    it.set_tensor(it.get_input_details()[0]["index"], x)
    it.invoke()
    return [it.get_tensor(d["index"]) for d in it.get_output_details()]


def onnx_ciktilarini_birlestir(oturum, ciktilar):
    """Kesilmiş tespit kafasını (reg_*/cls_*) TFLite biçimine (1, N, 16) / (1, N, 1) çevirir."""
    adlar = [o.name for o in oturum.get_outputs()]
    if not adlar[0].startswith("reg"):
        return ciktilar
    reg = np.concatenate([c.transpose(0, 2, 3, 1).reshape(1, -1, 16)
                          for a, c in zip(adlar, ciktilar) if a.startswith("reg")], 1)
    cls = np.concatenate([c.transpose(0, 2, 3, 1).reshape(1, -1, 1)
                          for a, c in zip(adlar, ciktilar) if a.startswith("cls")], 1)
    return [reg, cls]


def main():
    tfl, onx = Path(sys.argv[1]), Path(sys.argv[2])
    hatali = False
    for tfl_ad, onnx_ad, (lo, hi) in ESLER:
        oturum = ort.InferenceSession(str(onx / onnx_ad), providers=["CPUExecutionProvider"])
        boyut = oturum.get_inputs()[0].shape[2]
        en_buyuk = 0.0
        for tohum in range(5):
            x = np.random.RandomState(tohum).uniform(lo, hi, (1, boyut, boyut, 3)).astype(np.float32)
            ref = tflite_calistir(tfl / tfl_ad, x)
            out = onnx_ciktilarini_birlestir(oturum, oturum.run(None, {oturum.get_inputs()[0].name:
                                                                     x.transpose(0, 3, 1, 2)}))
            for r, o in zip(ref, out):
                en_buyuk = max(en_buyuk, float(np.abs(r - o.reshape(r.shape)).max()))
        durum = "TAMAM" if en_buyuk < 1e-2 else "FARKLI"
        hatali |= durum != "TAMAM"
        print(f"{onnx_ad:24s} <- {tfl_ad:36s} en büyük fark {en_buyuk:.2e}  {durum}")
    sys.exit(1 if hatali else 0)


if __name__ == "__main__":
    main()
