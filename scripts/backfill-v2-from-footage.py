"""Give enrolled students glintr100 (v2) embeddings from recorded class footage, without re-enrolling.

The original enrollment photos are not stored, so v2 cannot be computed from them. Instead: face crops from class
videos grouped per person (eval/<set>/<group>/*.jpg, see scripts/extract-eval-faces.py) are identified with the
EXISTING buffalo_l enrollment (the same rule the cameras use, but stricter: group mean >= --min-score and >= --margin
ahead of the runner-up, one group per student), then each crop's buffalo_l + glintr100 embeddings are added to that
student's face_embeddings (pose 'camera'). Dry run by default; --apply writes. Dev laptop only (service-role key from
apps/web/.env.local).

    apps\face-api\\.venv\\Scripts\\python.exe scripts\backfill-v2-from-footage.py eval\\provisional [--apply]
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import httpx
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "apps" / "face-api"))

from app.config import Settings
from app.engine import InsightFaceEngine
from app.quality import Limits, decode_image, evaluate


def unit(v: np.ndarray) -> np.ndarray:
    return v / (float(np.linalg.norm(v)) or 1.0)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folder", type=Path)
    ap.add_argument("--min-score", type=float, default=0.45)
    ap.add_argument("--margin", type=float, default=0.15)
    ap.add_argument("--max-per-student", type=int, default=12)
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--export-labels", type=Path, help="also copy the identified crops to <dir>/<student>/ for face-eval")
    args = ap.parse_args()

    env = dict(re.findall(r"^([A-Z0-9_]+)=(.*)$", (ROOT / "apps/web/.env.local").read_text(encoding="utf-8"), re.MULTILINE))
    url, key = env["NEXT_PUBLIC_SUPABASE_URL"].strip(), env["SUPABASE_SERVICE_ROLE_KEY"].strip()
    h = {"apikey": key, "Authorization": f"Bearer {key}"}
    rows = httpx.get(f"{url}/rest/v1/face_embeddings?select=student_id,embedding", headers=h, timeout=60).json()
    names = {p["id"]: p["full_name"] for p in httpx.get(f"{url}/rest/v1/profiles?select=id,full_name", headers=h,
                                                         timeout=60).json()}
    gallery: dict[str, list[np.ndarray]] = {}
    for r in rows:
        gallery.setdefault(r["student_id"], []).append(unit(np.asarray(json.loads(r["embedding"]), np.float32)))
    mats = {s: np.vstack(v) for s, v in gallery.items()}

    s = Settings(_env_file=None)
    eng = InsightFaceEngine(s.insightface_model, str(ROOT / "apps/face-api/models"), s.det_size)
    lim = Limits(40, s.min_det_score, s.min_blur_laplacian_var)

    plan: dict[str, list[tuple[float, list[float], list[float], Path]]] = {}
    for group in sorted(p for p in args.folder.iterdir() if p.is_dir()):
        crops = []
        for f in sorted(group.glob("*.jpg")):
            img = decode_image(f.read_bytes())
            r = evaluate(img, eng.detect(img), lim) if img is not None else None
            if r and r.ok and r.embedding and r.embedding_v2:
                crops.append((r.det_score or 0.0, r.embedding, r.embedding_v2, f))
        if not crops:
            continue
        # Score every crop against every student (max over their enrollment embeddings).
        table = {sid: [float((m @ unit(np.asarray(c[1], np.float32))).max()) for c in crops] for sid, m in mats.items()}
        mean = {sid: float(np.mean(v)) for sid, v in table.items()}
        ranked = sorted(mean.items(), key=lambda kv: -kv[1])
        (sid, best), second = ranked[0], ranked[1][1] if len(ranked) > 1 else 0.0
        # Purity: one folder = one face track, but a track can still jump to a neighbour's face. Most crops must
        # name the same student on their own, otherwise the folder is skipped (2026-11-29: a "black cap" group mixed
        # two students and stored one student's faces under the other).
        agree = sum(1 for i in range(len(crops)) if max(table, key=lambda s_: table[s_][i]) == sid) / len(crops)
        ok = best >= args.min_score and best - second >= args.margin and agree >= 0.8
        print(f"{group.name:16s} -> {names.get(sid, '?'):25s} mean={best:.3f} runner-up={second:.3f} "
              f"agree={agree:.0%} crops={len(crops)} {'OK' if ok else 'SKIP'}")
        if ok:
            plan.setdefault(sid, []).extend(crops)
    rows_by: dict[str, list[dict[str, object]]] = {}
    for sid, crops in plan.items():
        crops.sort(key=lambda c: -c[0])
        rows_by[sid] = [{"student_id": sid, "embedding": json.dumps(c[1]), "embedding_v2": json.dumps(c[2]),
                         "quality": c[0], "pose": "camera"} for c in crops[: args.max_per_student]]
        if args.export_labels:  # labelled set for scripts/face-eval.py (eval/ is gitignored)
            d = args.export_labels / re.sub(r"[^A-Za-z0-9_-]+", "_", names.get(sid, sid))
            d.mkdir(parents=True, exist_ok=True)
            for c in crops:
                (d / f"{c[3].parent.name}_{c[3].name}").write_bytes(c[3].read_bytes())
    plan = rows_by  # type: ignore[assignment]
    total = sum(len(v) for v in plan.values())
    print(f"plan: {total} rows for {sum(1 for v in plan.values() if v)} students")
    if not args.apply:
        print("dry run: nothing written (add --apply)")
        return 0
    for sid, items in plan.items():
        if not items:
            continue
        httpx.delete(f"{url}/rest/v1/face_embeddings?student_id=eq.{sid}&pose=eq.camera", headers=h,
                     timeout=60).raise_for_status()  # re-runs replace earlier camera rows
        httpx.post(f"{url}/rest/v1/face_embeddings", headers={**h, "Prefer": "return=minimal"}, json=items,
                   timeout=60).raise_for_status()
        print(f"written {len(items)} rows for {names.get(sid)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
