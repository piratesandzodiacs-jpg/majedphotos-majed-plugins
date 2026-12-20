---
type: decision
slug: spotlight-a-part-with-one-tracked
author: Claude
agent: claude-code
created: 2026-12-14
---
# Spotlight a part with one tracked keyframe mask, not per-frame segmentation --body Per-frame rembg (isnet) on glossy paint left holes and lost whole frames (silver bumper about 3% area), so the darkening flickered. SAM with points was right on 4 of 7 shots and took 5 s a frame. What works: one checked mask per shot, homography from ORB features inside the mask, reject mask-area jumps over 1%, then smooth. Darken grain-safe: f - k*blur(f,1.4). After darkening, a big white text fade-out reads as flicker in 51, so end text on a cut.

## Context

## Decision

## Alternatives

## Consequences
