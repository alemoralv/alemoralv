#!/bin/sh
# round 3 rebuild of the texture and strand inputs: sh build.sh 21 07 23 24 (each step is tried up to three times: OpenCV fails now and then on this machine)
cd "$(dirname "$0")"
for s in "$@"; do f=$(ls ${s}_*.py | head -1); for k in 1 2 3; do echo "== $f"; python -W ignore $f && break; [ $k = 3 ] && exit 1; done; done
