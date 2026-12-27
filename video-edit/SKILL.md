---
name: video-edit
description: Edit raw footage into a finished film end to end — survey clips, pick shots, sync to music, colour-correct log footage, build a DaVinci Resolve project, render with ffmpeg/NVENC, and review the result with a video model. Use when asked to edit, cut, grade, colour correct or "make a good video" from drone/FPV/action-cam clips (especially DJI D-Log M, gyroflow-stabilised), to sync cuts to music, to read DJI gyro/exposure/white-balance telemetry, or to script DaVinci Resolve on Linux.
---

# Editing footage into a film

Order that works: **survey → old projects → pick → music → cut list → grade → low-res draft → review → full render → verify**.
Never write to the source folder, never edit an existing Resolve project: make a new one, and put work files in a new folder on a real disk (check that `/tmp` is not a RAM disk).

Agree on these early, because they change everything: **target length**, music, whether recognisable people may appear, output fps/resolution. Song length is not a reason to pick a film length.

## 1. Survey

- `ffprobe` everything: codec, pix_fmt, fps, duration, colour tags, data streams.
- Extract 1 fps thumbnails, build timestamped contact sheets, and *look at them*.
  Decode on the GPU: `-hwaccel cuda -hwaccel_output_format cuda -vf "fps=1,scale_cuda=480:270,hwdownload,format=p010le,..."` (10-bit needs `p010le`, 8-bit `nv12`). Not every pix_fmt decodes on the GPU: RGB (`gbrp`) HEVC falls back to CPU silently. Preview from the camera originals if the processed files do.
- Apply the log→Rec.709 LUT to previews, otherwise everything looks flat.
- On a spinning disk, 3–4 parallel jobs; more just seeks.
- In scripts, list files with `printf '%s\n' *.MP4`, not `ls` (aliases inject colour codes), and give ffmpeg `-nostdin` or background jobs hang.
- Camera files split mid-flight: the end of one clip may continue in the next.

## 2. Learn from earlier edits

Resolve disk projects are SQLite (`.../Resolve Projects/Users/guest/Projects/<name>/Project.db`). **Copy, then read** `Sm2TiItem`: name, `Start`, `Duration`, `In` (in *timeline* frames, so divide by timeline fps), media path. `strings -e l` on the copy reveals the LUTs used.
Hand-picked ranges show taste, so use them as candidates. Do not assume the old grade was right; ask.

## 3. Measure candidates

- **Turn rate**: `scripts/djmd.py CLIP.MP4 START END` reads DJI per-frame telemetry (quaternions at ~2 kHz, ISO, shutter, white balance).
- **Speed**: DJI O4 metadata has no velocity, GPS or accelerometer. Use optical flow (75th percentile, lower half of the frame) as *apparent* speed.
- **Description**: have `gemini-3.8-flash` watch a 640x360, 15 fps proxy of each candidate and return strict JSON: description, score, best range, visible people, problems with times.
- **Destination**: also have it tag what the camera is *flying toward*, second by second.

Model output is a lead, not a fact: check the frames before relying on a timestamp.

## 4. Music

`scripts/accents.py track.wav` gives accents and a loudness curve.
- Do not trust a single tempo estimate. If several BPMs score about the same, the track has no fixed grid: cut on detected accents and phrase starts instead.
- Find the breakdown and the return. Put the best moment (leaving a tunnel, a reveal) exactly on the return, and work backwards to the shot's in-point. Find that source frame at 6+ fps, not from 1 fps thumbnails.
- Several songs: overlap the quiet tail, match loudness, then limit. Give each song a job (calm / build / fast).

## 5. Cut list

Keep it as JSON (clip, source start, film start/end frame, destination). Every later step reads it.
- **No two neighbouring shots toward the same landmark or the same view.** This is the mistake viewers notice first. Alternate destination *and* direction, and cap how often a landmark appears.
- Follow the real light: afternoon → golden hour → sunset. Jumping back and forth reads as an error.
- Calm sections: 12–25 s takes. Fast sections: also long, one continuous run beats many fragments.
- Trim drone shadow, propellers, take-off, jerky turns. Nudge the in-point by up to ~1 s so turns land on accents.
- Check for reused source ranges in code.

## 6. Colour

For log footage, one node per shot: **correction in log, then the camera maker's own LUT**. Use the LUT for that exact camera, and never apply it to files that already have one baked in.
- Match shots from telemetry: auto white balance drifts by thousands of kelvin within a flight. Shift each shot to one daylight point with a small opposite red/blue offset proportional to the mired difference; correct only ~70 % and clamp.
- Lift dark foregrounds with power (gamma), not offset. Aim for clean skies and natural greens.
- Saturation per shot: more for muted ones, less for already strong reds and oranges.
- `scripts/bake_lut.py` bakes correction + LUT into one cube, so ffmpeg and Resolve match (same slope/offset/power/saturation as Resolve's `SetCDL`).
- Always judge before/after sheets of *every* shot.

## 7. DaVinci Resolve from a script (Studio)

`resolve -nogui`, then `DaVinciResolveScript.scriptapp("Resolve")`. It still needs a display.
- `AppendToTimeline([{mediaPoolItem,startFrame,endFrame,mediaType,trackIndex,recordFrame}])` places clips exactly. Check start/end afterwards.
- `SetCDL({...})` takes strings. `GetNodeGraph().SetLUT(1, path)` takes a path relative to the LUT folder.
- **A hang is usually an invisible modal dialog.** Find it with `xdotool search --class resolve` and capture only that window (`import -window ID`).
- Rendering outside the registered media storage opens such a dialog on `AddRenderJob`. Check `GetMediaStorage().GetMountedVolumeList()` first.
- Set render settings one at a time; one rejected key makes the whole dict return False.
- Linux builds cannot write AAC. Remux the audio with ffmpeg.
- On PipeWire without a default ALSA rule it can spin on the sound device: point `ALSA_CONFIG_PATH` at a config that includes the system one and sets `pcm.!default { type pipewire }`.
- Single instance: a stuck process or crash reporter swallows new launches. Quit through the API; check with `pgrep -f`.
- If rendering stalls, do not sink time into it. Keep the project as the editable master and render the same cut list with ffmpeg.

## 8. Render

Draft first: 640x360, 15 fps, with the real music. Fix, re-render only changed shots, then go full size.
Full size: one file per shot, ~5 in parallel, then concat with stream copy:

```
ffmpeg -nostdin -hwaccel cuda -ss START -i CLIP -an \
  -vf "scale=in_range=tv:in_color_matrix=bt709,format=gbrp10le,lut3d=SHOT.cube:interp=tetrahedral,scale=out_range=tv:out_color_matrix=bt709,format=p010le" \
  -frames:v N -r 60000/1001 -c:v hevc_nvenc -preset p5 -profile:v main10 -rc vbr -cq 19 -b:v 90M -maxrate 140M -g 60 -tag:v hvc1 \
  -color_primaries bt709 -color_trc bt709 -colorspace bt709 -color_range tv SHOT.mp4
```

Count frames (`-frames:v`), not seconds. Keep the source frame rate: 60 → 25 fps judders. Also make a 1080p H.264 copy for browsers.

## 9. Review and verify

- Have `gemini-3.8-flash` (second opinion: `gemini-4-carbon-high`) watch the draft **with sound** and give it the cut times. Ask narrow questions: repeated neighbouring views, jerks, people, drone shadow, whether the key moment meets the music.
- Yourself: frame count, duration, colour tags, stills at the fades and the key moment.
- For watching over HTTP, use a server with Range support; Python's `http.server` cannot seek. Bind to one address and serve only the output files.

## Say it plainly

Tell the user which time is render time and which is film length. If a long job is running, say so, and check that it really progresses. Do not use `pkill -f` with a pattern that matches your own shell.
