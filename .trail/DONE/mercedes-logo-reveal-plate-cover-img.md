---
type: task
status: done
slug: mercedes-logo-reveal-plate-cover-img
author: Claude
agent: claude-code
created: 2026-12-08
tags: [video, plates, logo]
---
# Mercedes logo reveal + plate cover (IMG_7002, IMG_7003)

## Objective

## Plan

## Timeline
- 18:01 · Claude · claude-code  Decision (see Decisions/2026-12-08-plate-cover-always-brand-plate-cover): user circled brand/plate-cover.png (long Moosa Mohsin TRD design, 2000x423, 4.73:1) and said always use this plate, no changes. Every plate cover uses it as-is via 45_plate_cover.py --cover; never recolour, crop, add a frame or swap in logo-wide/mid/short. The cover quad keeps 4.73:1 on the plate plane (no stretch), centred on the holder and big enough to hide it fully.
- 18:27 · Claude · claude-code  Delivered benz-scene/benz_reveal.mp4 (2160x3840, 30fps, 13.9s, sfx track). Plate: yellow-colour edge fit + divider lines (scratch tools/fit_plate.py) for anchors; clip 7003's off-frame left end from per-edge projective extrapolation of the dividers; covered with brand/plate-cover.png via 45_plate_cover.py track --pad 0, quads pre-expanded 3.5% in plate space (keeps the design at ~4.73:1). Leftover-yellow check around the cover: zero plate pixels. Logo: benz-scene/render_benz.py (rise 0.9s, hit 1.08s, shine 1.55s, dive 4.3s).
- 18:27 · Claude · claude-code  done
