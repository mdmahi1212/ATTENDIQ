# Face recognition evaluation

> **2026-11-29 — first real-footage calibration.** Data: the 5-minute demo recordings (`demo/videos/door.mp4`,
> `room.MOV`), face crops cut by `scripts/extract-eval-faces.py`, grouped per person by clothing (beanie / cap /
> glasses / grey hoodie / cream jacket — independent of the face models), one mis-grouped track removed after an
> audit. **Limits:** 5 people only; pairs are camera-vs-camera (door + room), not enrollment-selfie-vs-camera; the
> crops are frames from one day. Treat thresholds as provisional and re-run with more people (and their enrollment
> selfies in each `eval/<name>/`) when possible.
>
> **Decision (edge):** accept = **0.40** on the buffalo_l scale; glintr100 scores are shifted **-0.05** (it scores
> strangers ~0.05 higher too), so glintr100 effectively accepts at 0.45. Both keep a ~0.08 margin over the worst
> stranger seen (0.319 / 0.369), and the gate still needs >= 2 agreeing crops + 0.08 margin to the runner-up; the room
> camera needs 3 frames over >= 8 s. Self-verify (phone, 1:1) and the duplicate-enrollment flag are unchanged
> (0.45 / 0.60): this data has no enrollment selfies.
>
> Re-run: `apps\edge\.venv\Scripts\python.exe scripts\extract-eval-faces.py <videos>`, name the folders into
> `eval/<person>/`, then `apps\face-api\.venv\Scripts\python.exe scripts\face-eval.py eval\<set> --min-face-px 40 --out docs\face-eval.md`.

Generated 2026-11-29 11:45 UTC by `scripts/face-eval.py` on `provisional/`.
Models: InsightFace buffalo_l (SCRFD det_10g + ArcFace w600k_r50) and, when present, antelopev2 glintr100
(ResNet-100 / Glint360K) on the same aligned crops; same quality gates as apps/face-api.

- People: 5; usable photos: 131; rejected photos: 62
- Project defaults: gate/room/self-verify match >= 0.45 (gate also votes over crops), duplicate flag > 0.60.

## buffalo_l (v1)

- Genuine pairs: n=1861 min=-0.001 p1=0.045 p5=0.188 median=0.669 p95=0.873 p99=0.936 max=0.960 mean=0.633
- Impostor pairs: n=6654 min=-0.158 p1=-0.075 p5=-0.036 median=0.071 p95=0.189 p99=0.233 max=0.319 mean=0.073

Accept when similarity >= threshold. FAR = impostor pairs accepted; FRR = genuine pairs rejected.

| threshold | FAR | FRR |
|---:|---:|---:|
| 0.25 | 0.51% | 6.45% |
| 0.30 | 0.03% | 7.31% |
| 0.35 | 0.00% | 8.11% |
| 0.40 | 0.00% | 9.35% |
| 0.45 | 0.00% | 11.93% |
| 0.50 | 0.00% | 17.62% |
| 0.55 | 0.00% | 24.77% |
| 0.60 | 0.00% | 32.40% |
| 0.65 | 0.00% | 44.98% |
| 0.70 | 0.00% | 59.00% |

- Highest impostor score: 0.319. Lowest threshold with zero false accepts: 0.35
- Approximate equal-error threshold: 0.25
- Suggested accept threshold (zero false accepts, else EER + 0.05): 0.35

Genuine:
```
-0.2..-0.1 |  0
-0.1..-0.0 |  1
-0.0..+0.1 | ### 43
+0.1..+0.2 | #### 55
+0.2..+0.3 | ### 37
+0.3..+0.4 | ### 38
+0.4..+0.5 | ############ 154
+0.5..+0.6 | ###################### 275
+0.6..+0.7 | ######################################## 495
+0.7..+0.8 | ######################################## 490
+0.8..+0.9 | ################# 206
+0.9..+1.0 | ##### 67
```
Impostor:
```
-0.2..-0.1 |  22
-0.1..-0.0 | ########### 949
-0.0..+0.1 | ######################################## 3439
+0.1..+0.2 | ####################### 2012
+0.2..+0.3 | ### 230
+0.3..+0.4 |  2
+0.4..+0.5 |  0
+0.5..+0.6 |  0
+0.6..+0.7 |  0
+0.7..+0.8 |  0
+0.8..+0.9 |  0
+0.9..+1.0 |  0
```

## glintr100 (v2, used for students enrolled with it)

- Genuine pairs: n=1861 min=-0.044 p1=0.076 p5=0.219 median=0.690 p95=0.881 p99=0.943 max=0.963 mean=0.652
- Impostor pairs: n=6654 min=-0.168 p1=-0.059 p5=-0.017 median=0.098 p95=0.220 p99=0.288 max=0.369 mean=0.100

Accept when similarity >= threshold. FAR = impostor pairs accepted; FRR = genuine pairs rejected.

| threshold | FAR | FRR |
|---:|---:|---:|
| 0.25 | 2.45% | 5.91% |
| 0.30 | 0.59% | 7.04% |
| 0.35 | 0.12% | 8.01% |
| 0.40 | 0.00% | 8.92% |
| 0.45 | 0.00% | 11.12% |
| 0.50 | 0.00% | 15.15% |
| 0.55 | 0.00% | 22.30% |
| 0.60 | 0.00% | 29.61% |
| 0.65 | 0.00% | 39.01% |
| 0.70 | 0.00% | 52.98% |

- Highest impostor score: 0.369. Lowest threshold with zero false accepts: 0.40
- Approximate equal-error threshold: 0.25
- Suggested accept threshold (zero false accepts, else EER + 0.05): 0.40

Genuine:
```
-0.2..-0.1 |  0
-0.1..-0.0 |  3
-0.0..+0.1 | ## 23
+0.1..+0.2 | #### 55
+0.2..+0.3 | #### 50
+0.3..+0.4 | ### 35
+0.4..+0.5 | ######### 116
+0.5..+0.6 | ##################### 269
+0.6..+0.7 | ################################# 435
+0.7..+0.8 | ######################################## 520
+0.8..+0.9 | ##################### 277
+0.9..+1.0 | ###### 78
```
Impostor:
```
-0.2..-0.1 |  21
-0.1..-0.0 | ######## 542
-0.0..+0.1 | ######################################## 2814
+0.1..+0.2 | ####################################### 2729
+0.2..+0.3 | ####### 509
+0.3..+0.4 | # 39
+0.4..+0.5 |  0
+0.5..+0.6 |  0
+0.6..+0.7 |  0
+0.7..+0.8 |  0
+0.8..+0.9 |  0
+0.9..+1.0 |  0
```

