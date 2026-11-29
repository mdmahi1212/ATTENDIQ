"""Model loading. InsightFace buffalo_l on CPU (onnxruntime): detection + recognition, plus the official
passive anti-spoofing addon (liveness.onnx, SHA-256 verified on download) when enabled."""

from __future__ import annotations

import logging
from collections.abc import Sequence
from pathlib import Path
from typing import Protocol

import numpy as np

from app.quality import DetectedFace

log = logging.getLogger("face_api.engine")


class FaceEngine(Protocol):
    model_name: str

    def detect(self, img: np.ndarray) -> Sequence[DetectedFace]: ...


class InsightFaceEngine:
    def __init__(self, model_name: str, root: str, det_size: int, liveness: bool = False,
                 liveness_threshold: float = 0.8) -> None:
        # Imported here so tests that use a fake engine never load onnx/insightface.
        from insightface.app import FaceAnalysis

        self.model_name = model_name
        self.liveness = liveness
        # "observe": every face still gets an embedding; the caller decides what a spoof means
        # (enrollment drops the photo, self-verify fails) instead of silently losing the embedding.
        extra = {"addons": ["liveness"], "liveness_mode": "observe", "liveness_threshold": liveness_threshold} if liveness else {}
        self._fa = FaceAnalysis(
            name=model_name,
            root=root,
            allowed_modules=["detection", "recognition"],
            providers=["CPUExecutionProvider"],
            **extra,
        )
        self._fa.prepare(ctx_id=0, det_size=(det_size, det_size))
        # Second, more accurate recogniser (antelopev2 glintr100, ResNet-100 / Glint360K) on the same aligned crop.
        self._rec2 = None
        rec2_path = Path(root) / "models" / "antelopev2" / "glintr100.onnx"
        if rec2_path.exists():
            from insightface.model_zoo import get_model

            self._rec2 = get_model(str(rec2_path), providers=["CPUExecutionProvider"])
            self._rec2.prepare(ctx_id=-1)
        else:
            log.warning("second recogniser not found at %s; buffalo_l only", rec2_path)
        self.model_name = f"{model_name}+glintr100" if self._rec2 is not None else model_name
        log.info("model loaded", extra={"model": model_name, "det_size": det_size, "liveness": liveness})

    def detect(self, img: np.ndarray) -> Sequence[DetectedFace]:
        faces = self._fa.get(img)
        if self._rec2 is not None:
            from insightface.utils import face_align

            for f in faces:
                if getattr(f, "kps", None) is None:
                    continue
                crop = face_align.norm_crop(img, landmark=f.kps, image_size=self._rec2.input_size[0])
                v = np.asarray(self._rec2.get_feat(crop), dtype=np.float32).ravel()
                f.embedding_v2 = v / (float(np.linalg.norm(v)) or 1.0)
        return faces
