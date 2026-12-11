# AttendIQ documentary (16:9, 1920x1080, ~3.5 min)

Paper-collage "case file" style: each scene builds up (photos, stamps, red strings) in sync with the narration.

- `script.py` narration · `tts.py` Microsoft neural voice (edge-tts) → `voice/`
- `collage.py` paper/photo/stamp primitives · `props.py` project drawings · `scenes.py` the 10 scenes
- `engine.py` timeline, float camera (sub-pixel, no shake), captions · `make.py` render + voice/music/sfx mix
- `assets/` (local only): `live_gate.mp4`, `live_inside.mp4` (recorded live windows), `room_end.jpg`, `room_timeline.jpg`; raw footage from `demo/videos/`

Run: `python tts.py` (only if the script changed), then `python make.py` → `AttendIQ_documentary.mp4`.
Preview one scene's last frame: `python make.py --still door 99`.

## 1:30 cut
`$env:DOC_CUT='short'; python tts.py; python make.py` -> `AttendIQ_documentary_90s.mp4`. Same 15 scenes with the
short script (`SCENES_SHORT` in `script.py`, leave-early and anti-cheating cases in full), read by
`en-US-AndrewMultilingualNeural` sped up 8 % with atempo (that model ignores the rate setting); `make.py` spreads the
time left after the voice as pauses so the video is exactly 90 s. Animations timed to a word the short script no
longer says keep their relative place in the scene (`scenes.at`).

