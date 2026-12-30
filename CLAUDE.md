# Image commands (/commands)

- The command dictionary lives in `500-commands.txt` at the repository root.
- When a message starts with one or more `/commands`, look each one up in `500-commands.txt` and apply its description to the generated image, together with the topic written after the commands.
- Several commands can be combined (e.g. `/portrait /goldenhour /kodak`): apply all of them together.
- If a command is not in the file, say so and suggest the closest command from the file.
- Any Arabic text inside an image must be written correctly, right to left, with properly joined letters.

<!-- trail:begin -->
# Garage videos (Moosa Mohsin TRD Garage)

- For any car clip, reel or montage, read and follow `garage-montage/skills/garage-montage/SKILL.md` first. It holds the owner's fixed rules, so do not ask him to repeat them.
- Every licence plate is covered automatically with the garage plate, locked to the real plate (tilt, perspective, entering and leaving the frame), using `garage-montage/skills/garage-montage/scripts/garage_plate.py`. Do not hand-write a new tracker.
- Deliver one file per video, 4K only. Do not render or send a lighter or second version unless he asks, so the work finishes faster.
- Every video ends the same way, never on black: the last car shot keeps moving, goes soft, fog rolls in and the small garage logo comes in two steps: the Corvette drops in from above alone, then the yellow name shoots out from behind it and locks in place, with a flash and a shine. Use `garage-montage/skills/garage-montage/scripts/garage_end.py`; song only, no effect sound there. The song plays at full strength to the last frame of every video: if the song itself stops or fades out, carry it on from the same song on the beat.
- Always: where a part was taken off, a red arrow points at the spot with its words above it (`scripts/garage_arrow.py`), part names as the car maker writes them; every change of shot and every arrow has a real sound on its own beat, mixed with the song.
- Colours of all lettering and graphics: only the four of the garage logo, always with red: yellow names, white work, red sides and arrows, black edges.
- Car logo from behind the roof: same tool, `--logo` and `--roof`, only when he asks for it.
- This repository is public: never commit raw clips or frames with readable plates.

## Project memory

This project's shared memory lives in `.trail/` (a Markdown Obsidian vault).

- Run `trail hot` to load the current context before you start.
- Do not edit `.trail/` by hand. Use the `trail` CLI so writes stay atomic,
  attributed, and append-only.
- Start work with `trail task "<title>"`, record progress with `trail note`,
  decisions with `trail decide`, and finish with `trail done <slug>`.
<!-- trail:end -->
