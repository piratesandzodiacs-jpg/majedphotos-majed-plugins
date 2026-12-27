#!/usr/bin/env bash
# Mustang GT reel: clean beat cut (ferrari-style), then the kinetic text layer.
# Usage: ./mustang.sh DIR_WITH_IMG_5677_5780_6440_6441_6442_6443 [en|ar]
set -euo pipefail
cd "$(dirname "$0")"
CLIPS="${1:?folder with the six Mustang clips}"

# One clip per shot (26 shots):
#   burst 7       : name reveal, GT lands on the tail-light shot
#   01 TEARDOWN   : 5677 hood up / wheel off, 6441 door open / front stripped
#   02 FRONT END  : 5780 + 6442, bumper off
#   03 PAINT BOOTH: 6440 x5 (chronological jump cuts)
#   finale 5      : tail lights between front views, "the result in part 2"
ORDER="6443,5677,6442,5780,6443,6441,6443,\
5677,6441,5677,6441,\
5780,6442,5780,6442,5780,\
6440,6440,6440,6440,6440,\
6443,6442,6443,5780,6443"

# end card: 5.5 s over the blurred shop (6442); the music keeps the last bar looping and fades out
# (--loop-end leaves out the song's own ending: a stop and one stray hit)
python3 clean.py --clips "$CLIPS" --audio audio/ferrari-phonk.m4a --length 13 --end 5.5 --loop-end \
  --end-bg 6442 --order "$ORDER" --out out/reel-clean.mp4
python3 kinetic.py "${2:-en}"   # en (default) or ar
