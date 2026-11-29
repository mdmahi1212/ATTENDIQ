# Face recognition evaluation

> **2026-11-29 (corrected) — real-footage calibration.** Data: the demo recordings (`demo/videos/door.mp4`,
> `room.MOV`); face crops cut per track by `scripts/extract-eval-faces.py`; each track identified by the existing
> buffalo_l enrollment (mean >= 0.45, >= 0.15 ahead of the runner-up, >= 80 % of its crops agreeing) - 6 students,
> 151 crops, 9027 impostor pairs. An earlier clothing-based grouping mixed two students in black caps; it is replaced.
> **Bias:** labels come from buffalo_l, so its genuine-pair numbers look better than they are (glintr100's are fairer).
> **Limits:** 6 people, camera-vs-camera pairs, one day.
>
> **Decision (edge):** accept = **0.40** on the buffalo_l scale; glintr100 scores are shifted **-0.05**, i.e. it
> accepts at 0.45. Worst stranger: 0.319 (buffalo_l) / 0.373 (glintr100) -> ~0.08 margin for both. Gate also needs
> >= 2 agreeing crops + 0.08 lead over the runner-up; room camera 3 frames over >= 8 s. Self-verify (0.45) and the
> duplicate-enrollment flag (0.60) unchanged.
>
> Re-run: `apps\edge\.venv\Scripts\python.exe scripts\extract-eval-faces.py <videos>`, then
> `appsace-api\.venv\Scripts\python.exe scriptsackfill-v2-from-footage.py eval\_unlabeled --export-labels evaluto`
> (dry run; `--apply` also stores glintr100 embeddings), then
> `appsace-api\.venv\Scripts\python.exe scriptsace-eval.py evaluto --min-face-px 40 --out docsace-eval.md`.

Generated 2026-11-29 14:22 UTC by `scripts/face-eval.py` on `auto/`.
Models: InsightFace buffalo_l (SCRFD det_10g + ArcFace w600k_r50) and, when present, antelopev2 glintr100
(ResNet-100 / Glint360K) on the same aligned crops; same quality gates as apps/face-api.

- People: 6; usable photos: 151; rejected photos: 0
- Project defaults: gate/room/self-verify match >= 0.45 (gate also votes over crops), duplicate flag > 0.60.

## buffalo_l (v1)

- Genuine pairs: n=2298 min=0.312 p1=0.390 p5=0.454 median=0.665 p95=0.868 p99=0.936 max=0.967 mean=0.661
- Impostor pairs: n=9027 min=-0.158 p1=-0.078 p5=-0.038 median=0.068 p95=0.187 p99=0.235 max=0.319 mean=0.071

Accept when similarity >= threshold. FAR = impostor pairs accepted; FRR = genuine pairs rejected.

| threshold | FAR | FRR |
|---:|---:|---:|
| 0.25 | 0.54% | 0.00% |
| 0.30 | 0.03% | 0.00% |
| 0.35 | 0.00% | 0.44% |
| 0.40 | 0.00% | 1.31% |
| 0.45 | 0.00% | 4.53% |
| 0.50 | 0.00% | 12.05% |
| 0.55 | 0.00% | 21.89% |
| 0.60 | 0.00% | 31.72% |
| 0.65 | 0.00% | 45.56% |
| 0.70 | 0.00% | 59.97% |

- Highest impostor score: 0.319. Lowest threshold with zero false accepts: 0.35
- Approximate equal-error threshold: 0.30
- Suggested accept threshold (zero false accepts, else EER + 0.05): 0.35

Genuine:
```
-0.2..-0.1 |  0
-0.1..-0.0 |  0
-0.0..+0.1 |  0
+0.1..+0.2 |  0
+0.2..+0.3 |  0
+0.3..+0.4 | ## 30
+0.4..+0.5 | ############### 247
+0.5..+0.6 | ############################ 452
+0.6..+0.7 | ######################################## 649
+0.7..+0.8 | ##################################### 600
+0.8..+0.9 | ############### 243
+0.9..+1.0 | ##### 77
```
Impostor:
```
-0.2..-0.1 |  28
-0.1..-0.0 | ########### 1287
-0.0..+0.1 | ######################################## 4826
+0.1..+0.2 | ##################### 2581
+0.2..+0.3 | ### 302
+0.3..+0.4 |  3
+0.4..+0.5 |  0
+0.5..+0.6 |  0
+0.6..+0.7 |  0
+0.7..+0.8 |  0
+0.8..+0.9 |  0
+0.9..+1.0 |  0
```

## glintr100 (v2, used for students enrolled with it)

- Genuine pairs: n=2298 min=0.166 p1=0.305 p5=0.446 median=0.686 p95=0.877 p99=0.941 max=0.968 mean=0.674
- Impostor pairs: n=9027 min=-0.168 p1=-0.058 p5=-0.016 median=0.097 p95=0.227 p99=0.288 max=0.373 mean=0.100

Accept when similarity >= threshold. FAR = impostor pairs accepted; FRR = genuine pairs rejected.

| threshold | FAR | FRR |
|---:|---:|---:|
| 0.25 | 2.76% | 0.44% |
| 0.30 | 0.59% | 0.91% |
| 0.35 | 0.11% | 1.57% |
| 0.40 | 0.00% | 2.74% |
| 0.45 | 0.00% | 5.31% |
| 0.50 | 0.00% | 10.62% |
| 0.55 | 0.00% | 19.19% |
| 0.60 | 0.00% | 28.81% |
| 0.65 | 0.00% | 39.12% |
| 0.70 | 0.00% | 54.26% |

- Highest impostor score: 0.373. Lowest threshold with zero false accepts: 0.40
- Approximate equal-error threshold: 0.30
- Suggested accept threshold (zero false accepts, else EER + 0.05): 0.40

Genuine:
```
-0.2..-0.1 |  0
-0.1..-0.0 |  0
-0.0..+0.1 |  0
+0.1..+0.2 |  1
+0.2..+0.3 | # 20
+0.3..+0.4 | ### 42
+0.4..+0.5 | ########### 181
+0.5..+0.6 | ########################## 418
+0.6..+0.7 | #################################### 585
+0.7..+0.8 | ######################################## 643
+0.8..+0.9 | #################### 320
+0.9..+1.0 | ##### 88
```
Impostor:
```
-0.2..-0.1 |  23
-0.1..-0.0 | ####### 693
-0.0..+0.1 | ######################################## 3926
+0.1..+0.2 | #################################### 3545
+0.2..+0.3 | ######## 787
+0.3..+0.4 | # 53
+0.4..+0.5 |  0
+0.5..+0.6 |  0
+0.6..+0.7 |  0
+0.7..+0.8 |  0
+0.8..+0.9 |  0
+0.9..+1.0 |  0
```

