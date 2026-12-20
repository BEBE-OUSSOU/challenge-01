#!/usr/bin/env python3
"""tf2onnx çıktısını TIDL hızlandırıcısına uygun hale getirir (bilgisayarda çalışır).

Yapılan iki değişiklik de modelin çıktısını değiştirmez (bkz. onnx_dogrula.py):
1. Kanal boyutundaki Pad katmanları (BlazeFace/FaceMesh'teki "channel_padding") eşdeğer bir
   1x1 Conv katmanıyla değiştirilir: ilk C kanal birim matrisle kopyalanır, eklenen kanallar sıfırdır.
   Conv TIDL'de kesin desteklenir; kanal boyutunda Pad ise CPU'ya düşebilir.
2. Yalnızca --kafa-kes verilirse (yüz tespit modelleri için): sondaki Transpose/Reshape/Concat
   katmanları atılır, model doğrudan tahmin kafalarının Conv çıktılarını (NCHW) verir. Yeniden biçimlendirme
   src/yuz_tespit.py içinde numpy ile yapılır. Böylece grafın tamamı evrişim katmanlarından oluşur.

Kullanım:
  python training/onnx_duzenle.py girdi.onnx cikti.onnx [--kafa-kes]
"""
import argparse

import numpy as np
import onnx
from onnx import helper, numpy_helper


def kanal_padlerini_conv_yap(model):
    graf = model.graph
    baslangic = {i.name: i for i in graf.initializer}
    sekiller = {}
    model_sekilli = onnx.shape_inference.infer_shapes(model)
    for deger in list(model_sekilli.graph.value_info) + list(model_sekilli.graph.input):
        sekiller[deger.name] = [d.dim_value for d in deger.type.tensor_type.shape.dim]

    yeni_dugumler, sayac = [], 0
    for dugum in graf.node:
        if dugum.op_type != "Pad":
            yeni_dugumler.append(dugum)
            continue
        padler = numpy_helper.to_array(baslangic[dugum.input[1]]).tolist()
        # NCHW için pads = [n0, c0, h0, w0, n1, c1, h1, w1]; yalnızca c1 > 0 olmalı
        if not (len(padler) == 8 and padler[5] > 0 and sum(padler) == padler[5]):
            yeni_dugumler.append(dugum)
            continue
        c = sekiller[dugum.input[0]][1]
        p = padler[5]
        agirlik = np.zeros((c + p, c, 1, 1), dtype=np.float32)
        agirlik[np.arange(c), np.arange(c), 0, 0] = 1.0
        ad = f"kanal_pad_conv_{sayac}"
        sayac += 1
        graf.initializer.append(numpy_helper.from_array(agirlik, ad + "_W"))
        yeni_dugumler.append(helper.make_node(
            "Conv", [dugum.input[0], ad + "_W"], list(dugum.output), name=ad,
            kernel_shape=[1, 1], strides=[1, 1], pads=[0, 0, 0, 0]))
    del graf.node[:]
    graf.node.extend(yeni_dugumler)
    print(f"{sayac} kanal Pad katmanı 1x1 Conv ile değiştirildi")
    return model


def tespit_kafasini_kes(model):
    """BlazeFace: sondaki Transpose/Reshape/Concat katmanlarını atar.

    Her tahmin kafasının (Conv) ham NCHW çıktısı yeni bir model çıktısı olur:
    reg_<izgara> (16*çapa sayısı kanal) ve cls_<izgara> (çapa sayısı kanal).
    Izgara boyutu büyükten küçüğe sıralanır; bu, MediaPipe'ın çapa sırasıyla aynıdır.
    """
    graf = model.graph
    ureten = {c: d for d in graf.node for c in d.output}
    sekilli = onnx.shape_inference.infer_shapes(model)
    sekiller = {v.name: [x.dim_value for x in v.type.tensor_type.shape.dim]
                for v in sekilli.graph.value_info}
    kafalar = {}
    for dugum in graf.node:
        if dugum.op_type not in ("Transpose", "Reshape"):
            continue
        kaynak = dugum.input[0]
        if kaynak in ureten and ureten[kaynak].op_type == "Conv":
            c, g = sekiller[kaynak][1], sekiller[kaynak][2]
            tur = "reg" if c % 16 == 0 and c >= 16 else "cls"
            kafalar[f"{tur}_{g}"] = kaynak
    sira = sorted(kafalar, key=lambda ad: (ad[:3] != "reg", -int(ad.split("_")[1])))
    assert sira and len(sira) % 2 == 0, kafalar
    for ad in sira:
        graf.node.append(helper.make_node("Identity", [kafalar[ad]], [ad], name=ad + "_cikti"))
    del graf.output[:]
    for ad in sira:
        graf.output.append(helper.make_tensor_value_info(ad, onnx.TensorProto.FLOAT, None))
    budanmis(model)
    print("Tespit kafası kesildi; çıktılar:", sira)
    return model


def budanmis(model):
    """Çıktılara katkısı olmayan düğümleri ve kullanılmayan sabitleri siler."""
    graf = model.graph
    gerekli = {o.name for o in graf.output}
    kalan = []
    for dugum in reversed(list(graf.node)):
        if any(c in gerekli for c in dugum.output):
            kalan.append(dugum)
            gerekli.update(dugum.input)
    del graf.node[:]
    graf.node.extend(reversed(kalan))
    kullanilan = {g for d in graf.node for g in d.input}
    kalan_sabit = [i for i in graf.initializer if i.name in kullanilan]
    del graf.initializer[:]
    graf.initializer.extend(kalan_sabit)


def main():
    ayr = argparse.ArgumentParser()
    ayr.add_argument("girdi")
    ayr.add_argument("cikti")
    ayr.add_argument("--kafa-kes", action="store_true")
    a = ayr.parse_args()
    model = onnx.load(a.girdi)
    model = kanal_padlerini_conv_yap(model)
    budanmis(model)
    if a.kafa_kes:
        model = tespit_kafasini_kes(model)
    model = onnx.shape_inference.infer_shapes(model)
    onnx.checker.check_model(model)
    onnx.save(model, a.cikti)
    print("kaydedildi:", a.cikti)


if __name__ == "__main__":
    main()
