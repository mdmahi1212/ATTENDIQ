# AttendIQ documentary (16:9, 1920x1080, ~3.5 min)

Paper-collage "case file" style: each scene builds up (photos, stamps, red strings) in sync with the narration.

- `script.py` narration · `tts.py` Microsoft neural voice (edge-tts) → `voice/`
- `collage.py` paper/photo/stamp primitives · `props.py` project drawings · `scenes.py` the 10 scenes
- `engine.py` timeline, float camera (sub-pixel, no shake), captions · `make.py` render + voice/music/sfx mix
- `assets/` (local only): `live_gate.mp4`, `live_inside.mp4` (recorded live windows), `room_end.jpg`, `room_timeline.jpg`; raw footage from `demo/videos/`

Run: `python tts.py` (only if the script changed), then `python make.py` → `AttendIQ_documentary.mp4`.
Preview one scene's last frame: `python make.py --still door 99`.

## 1:30 cut
`$env:DOC_CUT='short'; python tts.py; python make.py` -> `AttendIQ_documentary_90s.mp4`. About 1 min of
documentary (11 scenes of `SCENES_SHORT` in `script.py`; zoom, room and pipeline dropped), then the recorded live
demo class (28 s, copy `presentation/demo class video final.mp4` to `assets/live_demo.mp4`; scene `demo`, its
intro line spoken over the clip), then the 8/8 result card. The architecture is only named over its finished,
still 7-layer picture. Original Andrew voice at natural speed (never time-stretched: that sounded distorted). `make.py` spreads the time left after the voice as pauses (>= 0.6 s) so the video is exactly 90 s,
with longer cross-dissolves, half the camera move, quieter music ducked harder under the voice, softer effects.
Animations timed to a word the short script no longer says keep their relative place in the scene (`scenes.at`).
