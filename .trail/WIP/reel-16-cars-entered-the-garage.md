---
type: task
status: wip
slug: reel-16-cars-entered-the-garage
author: Claude
agent: claude-code
created: 2026-12-14
---
# Reel: 16 cars entered the garage, guess the priciest

## Objective

## Plan

## Timeline
- 14:38 · Claude · claude-code  New session took over from the handoff file. Repo is cloned on claude/peaceful-gauss-5gedvi and the scripts are there (51, 48, 49, 43, 05, sfx/bank.npz). Waiting for the owner to upload garage-montage-logos-real.mp4.
- 16:58 · Claude · claude-code  Owner shared a Drive folder: 10 raw 4K60 clips (IMG_7295-7309), not the logo montage. Paint-booth parts (GR hood, bumpers, panel), a G-Class, a BYD Qin and a front-stripped sedan, plus one landscape garage wide (7304). None of the 16 montage cars. Asking whether to build from these or wait for the montage.
- 17:02 · Claude · claude-code  Paint clips converted to 1440x2560 30fps in the scratchpad. Waiting for the montage upload.
- 18:35 · Claude · claude-code  Montage never arrived; owner said carry on. Built a 15 s paint-booth reel «خمّن السيارة من القطعة» from 7295-7300: 6 parts, 1-6 counter, end card «عرفت السيارات؟ اكتبها بالتعليقات» + handle. Owner asked to remove the garage logo from the end card. Passes 51_real_check with no warnings (text softened 1.6 px + footage's own grain; end card dims light only, as its own shot). Montage hook still to prepend when uploaded.
- 18:59 · Claude · claude-code  v2 per owner: English text (Anton), handle removed, every letter spins in 360 deg in 3D (perspective warp, staggered 35 ms, 0.62 s per turn; hook line shown on frame 0 then turns). Style copied from the owner's reference reel (breakdown done): constant zoom about 6%/s (out on first, wide and end shots, in on the middle), focus-pull blur out 6 frames and in 8 frames at cuts, hard first cut. Audio: each shot's own sound at an even level, a whoosh on every cut, no music. 51_real_check all passed.
- 19:37 · Claude · claude-code  v3 per owner: translucent black around each part (background lit at 45%, part untouched; end card background 38%, part 70%). Masks: one keyframe mask per shot (isnet / SAM points / both, chosen by eye), filled small reflection holes, carried to every frame by an ORB homography fitted on the part only; mask jumps over 1% area rejected; gaussian smoothing over ±4 frames. The hook text now leaves on the hard cut, because its fade-out over the dark background read as flicker (3.3). 51_real_check all passed.
