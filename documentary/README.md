# AttendIQ documentary (16:9, 1920x1080, ~3.5 min)

Paper-collage "case file" style: each scene builds up (photos, stamps, red strings) in sync with the narration.

- `script.py` narration · `tts.py` Microsoft neural voice (edge-tts) → `voice/`
- `collage.py` paper/photo/stamp primitives · `props.py` project drawings · `scenes.py` the 10 scenes
- `engine.py` timeline, float camera (sub-pixel, no shake), captions · `make.py` render + voice/music/sfx mix
- `assets/` (local only): `live_gate.mp4`, `live_inside.mp4` (recorded live windows), `room_end.jpg`, `room_timeline.jpg`; raw footage from `demo/videos/`

Run: `python tts.py` (only if the script changed), then `python make.py` → `AttendIQ_documentary.mp4`.
Preview one scene's last frame: `python make.py --still door 99`.

## 1:30 cut
`$env:DOC_CUT='short'; python tts.py; python make.py` -> `AttendIQ_documentary_90s.mp4`. All 15 documentary
scenes (`SCENES_SHORT` in `script.py`), then the recorded live demo class at 1:02 (copy
`presentation/demo class video final.mp4` to `assets/live_demo.mp4`; scene `demo`, played at 1.3x, its intro line
spoken over the clip), then the 8/8 result card at 1:23. The voice is synthesised at +20% (edge-tts rate, not a
time-stretch) with short pauses so everything fits 1:30. The architecture is only named over its finished,
still 7-layer picture. Original Andrew voice at natural speed (never time-stretched: that sounded distorted). `make.py` spreads the time left after the voice as pauses (>= 0.6 s) so the video is exactly 90 s,
with longer cross-dissolves, half the camera move, quieter music ducked harder under the voice, softer effects.
Animations timed to a word the short script no longer says keep their relative place in the scene (`scenes.at`).
