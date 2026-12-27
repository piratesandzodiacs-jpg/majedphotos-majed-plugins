# Orange dot film: beat map and shots

Moosa Mohsin TRD. 16:9, 1920x1080, 30 fps, 16.16 s. Track: `garage-reel/audio/ferrari-phonk.m4a`.
Accent orange `#FF6A13` on black `#0B0B0C`, white `#F5F5F5` type (Inter Display).

## Beat map (from `beats.py`, written to `beats.json`)

- Tempo 105.5 BPM, one beat every 0.569 s. Grid starts at 0.34 s.
- 0.00 to 3.17 intro (quiet). A strong stab at **2.59**.
- **3.17** the drop: first kick. Kicks run from there to 14.30.
- **14.30** last big drum hit. The track tails off and is silent from about 15.5.

| Time | Beat | What happens |
|---|---|---|
| 0.34 | grid 1 | Dot falls in and lands |
| 0.91, 1.48 | grid 2, 3 | Two bounces |
| 1.48 to 2.05 | | Pill draws round the dot, "SPORT DRIVE" label in |
| **2.59** | stab | Toggle flips ON, turns orange, OFF changes to ON |
| 2.98 to 3.17 | | Dot zooms to fill the frame |
| **3.17** | drop | Cut. "D" slams in, dot on top |
| 3.76, 4.32, 4.89, 5.46 | grid 7 to 10 | r, i, v, e slam in, the dot hops letter to letter |
| 6.03 | kick | Dot hops back and becomes the dot of the i |
| 6.59 | kick | Word punch |
| 6.85 to 7.16 | | Word lifts away, dot drops to the graph origin |
| **7.16** | kick | Graph axis draws |
| 7.74 to 11.15 | grid 14 to 20 | Dot climbs one point per beat, counter runs 0 to +22% |
| 11.15 | grid 20 | "+22%" turns orange and punches |
| **11.74** | kick | Cut to end card, dot lands centre |
| 12.29 | grid 22 | Dot wipes on "Moosa Mohsin TRD" |
| 12.86 | grid 23 | Dot wipes on "Performance garage" |
| 13.43 | grid 24 | Dot lands as the full stop |
| **14.30** | final hit | Ring burst, "0 compromises" slams in (0 in orange) |
| 15.45 to 16.1 | tail | Type fades, the dot leaves last |

## The four shots

1. **Toggle** (0.00 to 3.17). The dot is the knob of a "Sport Drive" switch.
2. **Hero word** (3.17 to 7.16). "Drive", and the dot is the dot on its i.
3. **Graph** (7.16 to 11.74). The dot draws the line up to +22%.
4. **End card** (11.74 to 16.16). Moosa Mohsin TRD / Performance garage. / 0 compromises.

## Render

```
python3 beats.py              # beat map -> beats.json
python3 render.py preview 2.6 6.1 11.2 14.4   # contact sheet -> out/sheet.jpg
python3 render.py video       # -> out/orange-dot-film.mp4 (about 50 s)
```
