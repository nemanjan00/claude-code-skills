---
name: video-edit
description: Edit raw footage into a finished film end to end — survey clips, pick shots, sync to music, colour-correct log footage, build a DaVinci Resolve project, render with ffmpeg/NVENC, and review the result with a video model. Use when asked to edit, cut, grade, colour correct or "make a good video" from drone/FPV/action-cam clips (especially DJI D-Log M, gyroflow-stabilised), to sync cuts to music or make a matching song with Suno, to read DJI gyro/exposure/white-balance telemetry, or to script DaVinci Resolve on Linux.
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
- On a spinning disk, 3–4 parallel jobs; more just seeks. If films are served from the same disk, run scans and renders with `ionice -c2 -n7`, or playback stalls. Cache probe results in a JSON file instead of scanning again.
- In scripts, list files with `printf '%s\n' *.MP4`, not `ls` (aliases inject colour codes), and give ffmpeg `-nostdin` or background jobs hang.
- Camera files split mid-flight: the end of one clip may continue in the next.

- **Review every clip, not only the obvious ones.** Compare the list of reviewed files with the list of source files before cutting. The best shot of the day often sits in a folder you skipped. Ask the owner which moment they remember best.
- Low-resolution proxies (GoPro `.LRV`, Insta360 `.lrv`) share the timing of the masters and are ideal for sheets, model review and drafts.
- Check dates: folders for one event can hold clips from another trip.

### Backlog of many recordings

- Group clips by the date **inside the file** (`exiftool CreateDate`, UTC), never by file time. Show the user one picture row per day and let them say what each day is, what must be edited, and what must never be used. Write that down.
- Check the user's channel first: a day may already be published. Compare upload dates with recording dates: a video uploaded before a day was recorded cannot contain it, even if the place is the same.
- Ask which cameras matter (drone, phone, action cam, camera) before scanning everything.
- Keep the day overview as a page with a status per day (not edited, skipped and why, done with link), and rebuild it as films are finished. When asked what is left, answer from the file list, not from memory.
- For an overview, take single frames with `-ss` before `-i`, several in parallel. It is much faster than decoding whole clips.
- Find the place from the GPS of phone photos taken on the same day. Without GPS, a place name is a guess: ask before it goes into a title, thumbnail, file name and description. Similar landmarks fool both you and the model.
- Search the phone photo library too. Exports from drone apps, action cams and phones have other names, so a search for `DJI_*` misses whole trips. List by date and look for other cameras of the same event.
- One builder script plus a small cut list per film beats a new script per film. Queue stabilisation, final renders and publishing in the background while drafting the next film, but limit parallel GPU jobs: `out of memory` in the encoder means a missing shot. Do not run stabilisation, film renders and Shorts at the same time; chain them.

### Goggle recordings (DVR) and overlay text

Goggle recordings (1080p, normal colour, no gyro data) may have black borders and flight data burned in.
- **Use the onboard original when it exists.** `scripts/find_original.py DVR_DIR ONBOARD_DIR...` matches recording time plus duration. Matching duration alone is usually a coincidence. A file counter that runs on without a gap means that camera did not record in between; internal storage of the drone is then the last place to look.
- Judge by resolution and encoder tag, not by folder name: a folder called `dvr` can hold onboard files.
- **"No DVR" is about quality, not permission to drop content.** If the key moment of the day exists only as DVR, say so and ask before cutting it. Default: DVR as fallback, and tell the user which shots are DVR.
- Ask whether to clean the overlay or keep it raw. Raw overlay looks authentic, and warnings such as LOW BATTERY can be the joke of the film. If kept, check it for coordinates.
- To clean: `scripts/osd.py` finds text that stays in one place, fills it in and crops the border. Text close to the frame edge is better cropped. Stabilise with `vidstabdetect`/`vidstabtransform`; clips with gyro data go through the Gyroflow command line (10-bit HEVC out).

## 2. Learn from earlier edits

Resolve disk projects are SQLite (`.../Resolve Projects/Users/guest/Projects/<name>/Project.db`). **Copy, then read** `Sm2TiItem`: name, `Start`, `Duration`, `In` (in *timeline* frames, so divide by timeline fps), media path. `strings -e l` on the copy reveals the LUTs used.
Hand-picked ranges show taste, so use them as candidates. Do not assume the old grade was right; ask.

## 3. Measure candidates

- **Turn rate**: `scripts/djmd.py CLIP.MP4 START END` reads DJI per-frame telemetry (quaternions at ~2 kHz, ISO, shutter, white balance).
- **Speed**: DJI O4 metadata has no velocity, GPS or accelerometer. Use optical flow (75th percentile, lower half of the frame) as *apparent* speed.
- **Description**: have `gemini-3.8-flash` watch a 640x360, 15 fps proxy of each candidate and return strict JSON: description, score, best range, visible people, problems with times.
- **Destination**: also have it tag what the camera is *flying toward*, second by second.

- **Calm stretches in a long drone take**: `scripts/calm.py CLIP.mp4` prints pan, tilt and roll per second plus the calmest windows. A long climb, a short fast pan, then stillness is usually a reveal over a summit: keep it as one uncut take and land the title when the view opens.
- **Peaks in action footage**: per-second loudness, motion and foam (bright, low-saturation pixels) rank rapids and splashes quickly. Confirm by eye: a camera inside a bag scores high too.

Model output is a lead, not a fact: check the frames before relying on a timestamp.

## 4. Music

`scripts/accents.py track.wav` gives accents and a loudness curve.
- Do not trust a single tempo estimate. If several BPMs score about the same, the track has no fixed grid: cut on detected accents and phrase starts instead.
- Find the breakdown and the return. Put the best moment (leaving a tunnel, a reveal) exactly on the return, and work backwards to the shot's in-point. Find that source frame at 6+ fps, not from 1 fps thumbnails.
- **One film, one song.** Unrelated tracks in a row sound like filler, even with matched keys and loudness. If one song is too short, prefer a quieter version of the *same* song before it, separated by a natural breath.
- Read the library's tags before pairing or proposing a track (genre, instruments, mood). "Synth" means electronic.
- To shorten a song after losing shots, remove whole phrases (for example 16 bars) with a ~40 ms crossfade on the downbeat, and keep the original ending. In free passages, join two quiet points with a longer fade.
- A fixed grid can drift by half a second within 90 s. When two tempo estimates disagree, snap each cut to a measured onset.
- Joining inside a song: go from one phrase pause to another, or by whole bars when the tempo is truly fixed. Do not crossfade mid-phrase.
- Ask for two or three reference songs early. They settle style faster than any adjective.

### Generated music (Suno MCP or similar)

- Check plan, allowed models and prices first. Rights usually depend on the plan active *when the song is made*, so subscribe before the final version.
- Every request makes several takes. Say how many you will make, stop there, and **give the user one link to judge**, as plain text, with the second to start at.
- Describe a reference song's era, instruments and mood; write original lyrics and melody. Never copy the song.
- Put excluded styles in the negative field ("synthesizer, drum machine, EDM"), and ask for fewer instruments than you think you need.
- Let the lyrics tell the story of the picture (dark cave, then lift into light) and line up the lift with the key moment.
- An extension keeps the tempo of its source. "Double time" in the prompt barely changes it.
- Use the generated pieces whole. Set their start so the chorus meets the key moment, then re-time the picture, not the music. Request exact lengths instead of trimming.
- A cover of the finished song (solo guitar, no drums) makes a matching calm opening in the same key.
- Word timings and beat maps from the service are ideal for placing cuts.

- **Songs with jokes from the footage** work very well for private films: write the lyrics from real quotes and events, leave a full stop for the punchline, then put the matching shot on each line using the word timings.
- The song's own instrumental parts make good music beds earlier in the film, so the theme is known before the vocals arrive. Fade beds out over 0.5-1.5 s, or stop them exactly on a cut.

### Original sound

For people and action, the original sound is half the film. Let it lead in the first part (short interviews, commands, laughter), and give the song a later part with the original sound about 10 dB lower.
- Time speech with a local Whisper model (`large-v3`, language set) and cut between words. On wind and water it invents phrases such as "thanks for watching": ignore those.
- Open with a question, cut hard from the funniest answer to the action, and bring that answer back at the end.
- Level each shot to a target loudness with a limited gain range, 30-50 ms fades at every cut, limiter last.
- Ask whether the film is private or public before cutting swearing, alcohol or cigarettes. Report them; do not censor on your own.

## 5. Cut list

Keep it as JSON (clip, source start, film start/end frame, destination). Every later step reads it.
- **No two neighbouring shots toward the same landmark or the same view.** This is the mistake viewers notice first. Alternate destination *and* direction, and cap how often a landmark appears.
- Follow the real light: afternoon → golden hour → sunset. Jumping back and forth reads as an error.
- Calm sections: 12–25 s takes. Fast sections: also long, one continuous run beats many fragments.
- **Cut before a turn begins.** A swing in the last half second of a shot, followed by a shot moving the other way, reads as an abrupt change of direction. `scripts/motion.py draft.mp4 CUTS` lists swings.
- **No near-hovers.** The same script lists the slowest stretches; check them by eye, because water and sky read as slow.
- Do not hide a hover with a morph or blend. Cut away to a shot that adds meaning (the same place from outside), then return.
- Trim propellers, take-off, jerky turns, people passed at close range. Nudge the in-point by up to ~1 s so turns land on accents.
- Check for reused source ranges in code.

## 6. Colour

For log footage, one node per shot: **correction in log, then the camera maker's own LUT**. Use the LUT for that exact camera, and never apply it to files that already have one baked in.
- Match shots from telemetry: auto white balance drifts by thousands of kelvin within a flight. Shift each shot to one daylight point with a small opposite red/blue offset proportional to the mired difference; correct only ~70 % and clamp.
- Lift dark foregrounds with power (gamma), not offset. Aim for clean skies and natural greens.
- Saturation per shot: more for muted ones, less for already strong reds and oranges.
- Mixed cameras: convert each source first (GoPro GP-Log LUT, phone HLG through `zscale` + `tonemap`, action cam as is), then match exposure per shot. Measure the mean log luma of a few frames, turn it into a gamma towards a per-camera target, apply about 65 % and clamp to 0.85-1.5. Fade the gamma out towards white to protect skies.
- **ffmpeg's `eq` filter works in 8 bits** and bands skies. Use `lutrgb`, `curves` and `colorchannelmixer` on `gbrp10le`.
- Vertical phone clips: fit the height over a blurred, darkened copy of themselves.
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

- **Force one pixel format as the last filter of every shot.** Blend filters can silently switch to 4:4:4; one such segment breaks browser playback, and confuses check images made across the join.
- **Never overwrite a cut the user has seen.** A new version gets its own folder and page, and the old cut list stays, so either can be rebuilt.
- Verify each segment's frame count and pixel format before joining. Keep finished segments and re-render only the shots whose cut list entry changed.
- Run long renders detached (`setsid nohup`), write to a temporary name, and rename when complete, so the shared link never serves half a file.

Time one or two full-size shots before promising a finish time. 5K HEVC decoding needs a lot of GPU memory: 3 jobs in parallel on 16 GB.
In zsh write `${VAR}:text`, not `$VAR:text` (`:t` is a modifier); a `:` inside `drawtext` text must be escaped.

Count frames (`-frames:v`), not seconds. Keep the source frame rate: 60 → 25 fps judders. Also make a 1080p H.264 copy for browsers.

## 9. Review and verify

- Have `gemini-3.8-flash` (second opinion: `gemini-4-carbon-high`) watch the draft **with sound** and give it the cut times. Ask narrow questions: repeated neighbouring views, jerks, people, drone shadow, whether the key moment meets the music.
- **Test the judge.** Ask the same question about untouched material. If the model reports a "bad edit" in the original song, its verdict on your edit is worthless. Models also disagree with each other, and with a service's own rating of its output. The user's ears win.
- Read a full-size crop of every car and every close person in the final file. Replace shots with readable licence plates or boat registrations. People seen from behind or far away are the safest choice for walks and beaches. Repeat this after every re-edit: a wider crop, an earlier in-point or a raw frame brings plates back.
- Before suggesting publication, ask whether flying was allowed there (nature reserves, cities, events). If the user has doubts, suggest private, not unlisted: a link can be shared.
- At public or solemn events, use high shots without recognisable faces, state only sourced facts, and keep the edit calm.
- Publish the page only after the video file exists, and check for active downloads before restarting the server.
- Yourself: frame count, duration, colour tags, stills at the fades and the key moment.
- For watching over HTTP, use a server with Range support; Python's `http.server` cannot seek. Bind to one address and serve only the output files.
- When the content changes, update title, description and thumbnail too. Compare the public video's length and description with the current version; the text often stays old.
- If the user publishes from another machine, put the title, description (with chapters), tags and a download button on that page. Clipboard access needs HTTPS, so select the text as a fallback.

## 10. Shorts from finished films

`scripts/shorts.py` makes a contact sheet with the crop drawn in, then renders vertical clips with a hook.
- Start and end on shot cuts of the film: they already sit on the beat. 12-30 s each.
- Choose the crop per shot from the sheet. The centre works for forward flight; towers, boats, people and the sun are usually off-centre.
- Skip parts with titles or captions burned in, including their fades. A vertical crop cuts them in half.
- Hook of 2-5 words, large, first 3 s, not split inside a word. It must match what is on screen.
- Language: English where the picture explains itself (FPV, abandoned places, landscapes), the local language where the joke or place is local. Keep the place name in the title.
- Name the downloads after the title: YouTube Studio uses the file name as the default title. Links in Shorts descriptions are not clickable, so remind the user of the "Related video" field.
- Suggest one or two a day, strongest first, not all at once, and adjust the hooks after the first results.
- Shorts can reach far more people than the film. Point out clips where friends are recognisable, and leave out private, unlisted and solemn films.
- After a batch: count failures, run those again, then look at the first and a middle frame of **every** clip.

## Working with the user

- Offer one option with a recommendation, not a list to audition. When they delegate a choice, decide.
- When they report a problem, find it by measurement across the *whole* film, since the same flaw is usually elsewhere too.
- Before saying a fix is or is not in the version they saw, check the published file's time.

Tell the user which time is render time and which is film length. If a long job is running, say so, and check that it really progresses. Do not use `pkill -f` with a pattern that matches your own shell.
