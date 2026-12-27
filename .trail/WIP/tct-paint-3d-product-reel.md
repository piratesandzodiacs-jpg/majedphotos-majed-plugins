---
type: task
status: wip
slug: tct-paint-3d-product-reel
author: Claude
agent: claude-code
created: 2026-12-04
---
# TCT paint 3D product reel

## Objective

## Plan

## Timeline
- 13:52 · Claude · claude-code  v1 rendered: 9:16 60fps 26s reel in the motionsites 'Kombucha Bottles' style (cream bg, colour blob per brand, PAINT·POLISH·PROTECT on an arc). 12 products from official web packshots (user said not to use his shelf photos, only to identify products): Sikkens, PPG, Octoral, De Beer, AutoLux, Hymax, Farecla, Karocle, Abel, 3M, Car Shine, DeVilbiss. Sayaara Shine has no web images, left out. Real 3D via three.js: round items are lathe meshes from their silhouette with the photo projected front/back, Sikkens/Karocle are boxes, Hymax pair and spray gun are flat and only rock. Logo cut from the letterhead. English only. No music yet. Render: node tct-reel/capture.js all 60, then ffmpeg.
- 15:46 · Claude · claude-code  Instagram launch pitch made: phone mockup of the TCT profile (handle suggestion topcolourstrading, bio, 5 highlights) with the first 9 posts, plus the 9 posts at 1080x1350 in tct-reel/ig/out. Grid: reel cover, who we are, brands we carry (15 brands seen in his shelf photos), announcement posts for Sikkens/PPG/Hymax/Farecla in the style of the Hymax N09 banner he sent, inside-the-shop reel (his shelf photo), Farecla, get in touch. Feature icons use only facts printed on the labels. User will collect product photos per brand for the full announcement series. Render: node tct-reel/ig/shoot.js posts / profile.
