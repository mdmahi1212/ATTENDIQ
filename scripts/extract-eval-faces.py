"""Cut labelled-to-be face crops out of recorded class videos for threshold calibration (scripts/face-eval.py).

Usage (repo root, edge venv - it has the GPU models):
    apps\\edge\\.venv\\Scripts\\python.exe scripts\\extract-eval-faces.py demo\videos\\door.mp4 demo\videos\room.MOV

Writes eval/_unlabeled/<video>_t<track>/*.jpg (one folder per face track = one person walking in / sitting) and
eval/_unlabeled/overview.jpg (one tile per folder). Then rename each folder to the person's name and move it to
eval/<name>/ (merge folders of the same person; delete strangers/blurry ones), add each person's enrollment-style
selfies if you have them, and run face-eval.py. eval/ is gitignored: these are faces, never commit them.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "apps" / "edge"))

from edge.detector import InsightFaceDetector
from edge.tracker import IouTracker


def crop(frame: np.ndarray, box: tuple[float, float, float, float], margin: float = 0.8) -> np.ndarray:
    x1, y1, x2, y2 = box
    w, h = x2 - x1, y2 - y1
    h_img, w_img = frame.shape[:2]
    a, b = max(0, int(x1 - margin * w)), max(0, int(y1 - margin * h))
    c, d = min(w_img, int(x2 + margin * w)), min(h_img, int(y2 + margin * h))
    return frame[b:d, a:c].copy()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("videos", nargs="+", type=Path)
    ap.add_argument("--out", type=Path, default=ROOT / "eval" / "_unlabeled")
    ap.add_argument("--fps", type=float, default=6.0, help="frames analysed per second of video")
    ap.add_argument("--min-face-px", type=int, default=50)
    ap.add_argument("--per-track", type=int, default=6, help="crops kept per track (largest, sharpest)")
    ap.add_argument("--min-crops", type=int, default=3)
    args = ap.parse_args()

    det = InsightFaceDetector(ROOT / "apps" / "face-api" / "models", rec2=False)
    args.out.mkdir(parents=True, exist_ok=True)
    tiles: list[tuple[str, np.ndarray]] = []
    for video in args.videos:
        cap = cv2.VideoCapture(str(video))
        fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
        step = max(1, round(fps / args.fps))
        tracker = IouTracker(near=1.0, max_missed=int(args.fps * 2))
        best: dict[int, list[tuple[float, np.ndarray]]] = {}
        tiled = "room" in video.stem.lower()  # seated people far away: search tiles like the edge does
        i = 0
        while cap.grab():
            if i % step == 0:
                _, frame = cap.retrieve()
                faces = [f for f in det(frame, 2 if tiled else 1) if f.box[2] - f.box[0] >= args.min_face_px]
                touched, _ = tracker.update([(f.box, f.det_score, None) for f in faces], i / fps)
                for tr in touched:
                    q = (tr.box[2] - tr.box[0]) * next((f.det_score for f in faces if f.box == tr.box), 0.0)
                    best.setdefault(tr.track_id, []).append((q, crop(frame, tr.box)))
                    best[tr.track_id] = sorted(best[tr.track_id], key=lambda x: -x[0])[: args.per_track * 3]
            i += 1
        cap.release()
        kept = 0
        for tid, items in best.items():
            if len(items) < args.min_crops:
                continue
            folder = args.out / f"{video.stem}_t{tid:03d}"
            folder.mkdir(exist_ok=True)
            # spread over the track: every k-th of the best crops, not 6 near-identical neighbours
            k = max(1, len(items) // args.per_track)
            for n, (_, img) in enumerate(items[::k][: args.per_track]):
                cv2.imwrite(str(folder / f"{n}.jpg"), img)
            tiles.append((folder.name, items[0][1]))
            kept += 1
        print(f"{video.name}: {kept} face tracks saved")
    if tiles:
        cells = []
        for name, img in tiles:
            t = cv2.resize(img, (160, 160))
            cv2.rectangle(t, (0, 136), (160, 160), (0, 0, 0), -1)
            cv2.putText(t, name[-12:], (3, 154), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 255), 1)
            cells.append(t)
        while len(cells) % 8:
            cells.append(np.zeros((160, 160, 3), np.uint8))
        sheet = np.vstack([np.hstack(cells[r:r + 8]) for r in range(0, len(cells), 8)])
        cv2.imwrite(str(args.out / "overview.jpg"), sheet)
        print(f"overview: {args.out / 'overview.jpg'} ({len(tiles)} folders)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
