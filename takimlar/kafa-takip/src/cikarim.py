"""ONNX Runtime oturumu: TIDL hızlandırıcısı varsa onu, yoksa CPU'yu kullanır.

T3 Gemstone O1'de (Edge AI 11.0) onnxruntime, TIDLExecutionProvider ile gelir. TIDL, modelin
önceden derlenmiş "artifacts" klasörünü ister (training/tidl_derle.py ile bilgisayarda üretilir,
model/tidl/<model-adi>/ altına konur). Klasör yoksa ya da sağlayıcı yoksa aynı model CPU'da
(Cortex-A53) çalışır; sonuç aynıdır, yalnızca hız farklıdır.
"""
from __future__ import annotations

import os
from pathlib import Path

import numpy as np
import onnxruntime as ort

TIDL = "TIDLExecutionProvider"
CPU = "CPUExecutionProvider"


def _artifacts_hazir(klasor: Path) -> bool:
    return klasor.is_dir() and any(klasor.glob("*.bin"))


class OnnxModel:
    """Tek girişli bir ONNX modeli. `calistir(x)` çıktıların listesini döndürür."""

    def __init__(self, model_yolu: str | Path, artifacts: str | Path | None = None,
                 hizlandirici: str = "otomatik", is_parcacigi: int = 0):
        model_yolu = Path(model_yolu)
        artifacts = Path(artifacts) if artifacts else None
        mevcut = ort.get_available_providers()
        tidl_istendi = hizlandirici in ("otomatik", "tidl")
        tidl_var = TIDL in mevcut and artifacts is not None and _artifacts_hazir(artifacts)
        if hizlandirici == "tidl" and not tidl_var:
            raise RuntimeError(
                f"TIDL istendi ama kullanılamıyor (sağlayıcılar: {mevcut}, artifacts: {artifacts})")

        secenekler = ort.SessionOptions()
        if is_parcacigi:
            secenekler.intra_op_num_threads = is_parcacigi
        if tidl_istendi and tidl_var:
            # TIDL derlenirken grafiğe dokunulmamıştı; çalıştırırken de optimizasyon kapalı olmalı.
            secenekler.graph_optimization_level = ort.GraphOptimizationLevel.ORT_DISABLE_ALL
            saglayicilar = [TIDL, CPU]
            saglayici_ayarlari = [{"platform": "J7", "version": "7.2",
                                   "artifacts_folder": str(artifacts)}, {}]
        else:
            saglayicilar, saglayici_ayarlari = [CPU], [{}]

        self.oturum = ort.InferenceSession(str(model_yolu), sess_options=secenekler,
                                           providers=saglayicilar,
                                           provider_options=saglayici_ayarlari)
        self.giris = self.oturum.get_inputs()[0].name
        self.cikis_adlari = [c.name for c in self.oturum.get_outputs()]
        self.saglayici = self.oturum.get_providers()[0]
        self.ad = model_yolu.stem

    def calistir(self, x: np.ndarray) -> list[np.ndarray]:
        return self.oturum.run(None, {self.giris: np.ascontiguousarray(x, dtype=np.float32)})

    def __repr__(self) -> str:
        return f"{self.ad} [{'TIDL hızlandırıcı' if self.saglayici == TIDL else 'CPU'}]"


def model_klasoru() -> Path:
    """Takım klasöründeki model/ dizini (src/ ile aynı seviyede)."""
    return Path(os.environ.get("MODEL_DIZINI", Path(__file__).resolve().parent.parent / "model"))
