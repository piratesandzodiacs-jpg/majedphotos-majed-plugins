---
type: decision
slug: blur-transitions-and-3d-text-keep
author: Claude
agent: claude-code
created: 2026-12-14
---
# Blur transitions and 3D text keep the footage grain --body Focus-pull blur: blur the zoomed frame, then add back its own high-pass residual so 51 grain_global stays green (3%). The 3D letter spin warps the softened glyph per frame; when a letter is exactly edge-on, skip it (singular homography). If the hook text starts edge-on, frame 0 is empty, so for the cover the hook line starts facing and turns once.

## Context

## Decision

## Alternatives

## Consequences
