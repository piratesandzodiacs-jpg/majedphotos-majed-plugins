---
type: decision
slug: end-card-dims-as-its-own
author: Claude
agent: claude-code
created: 2026-12-14
---
# End card dims as its own shot, light only, not a fade inside a shot --body A brightness ramp inside a shot reads as flicker and lowers grain in 51_real_check. Cut to the end card shot already dimmed: Y' = Y - 0.5*(blur(Y)-16), chroma halved, which keeps the full grain. Bake it into the --src version too. Text: blur glyphs about 1.6 px and add the footage's own high-pass grain (shifted) under the text, at 0.75. 51 fix made text sharper and dropped audio here.

## Context

## Decision

## Alternatives

## Consequences
