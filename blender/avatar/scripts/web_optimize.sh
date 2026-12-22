#!/usr/bin/env bash
# Turns the Blender master export into a web-sized copy of the detailed model.
#
#   bash blender/avatar/scripts/web_optimize.sh [master.glb] [out.glb]
#
# The site shows the point version (points_from_master.mjs), so by default this writes the
# optimised detailed model beside the saved master, not into assets/.
#
# Needs @gltf-transform/cli (v4). Set GLTF_TRANSFORM to the folder that has it
# installed, or have `gltf-transform` reachable through npx from the current folder.
# Geometry and animation are meshopt-compressed (EXT_meshopt_compression, decoded by
# vendor/three/meshopt_decoder.module.js) and textures become WebP (EXT_texture_webp).
# Colour maps keep 2048 px; roughness and normal maps go to 1024 px.
set -euo pipefail

here="$(cd "$(dirname "$0")/.." && pwd)"
src="${1:-$here/work/alex_master.glb}"
out="${2:-$here/detailed/alex_detailed_web.glb}"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT

gt() { ( cd "${GLTF_TRANSFORM:-.}" && npx --no-install gltf-transform "$@" ); }

gt resample "$src" "$tmp/1.glb"
gt prune "$tmp/1.glb" "$tmp/2.glb" --keep-attributes false
gt resize "$tmp/2.glb" "$tmp/3.glb" --pattern "*_orm" --width 1024 --height 1024
gt resize "$tmp/3.glb" "$tmp/4.glb" --pattern "*_normal" --width 1024 --height 1024
gt webp "$tmp/4.glb" "$tmp/5.glb" --quality 86
gt meshopt "$tmp/5.glb" "$out" --level medium
ls -l "$out"
