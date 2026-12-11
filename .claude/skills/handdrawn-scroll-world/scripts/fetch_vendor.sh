#!/usr/bin/env bash
# Puts three.js (0.182, the version Mr. Panda uses), its GLTF/KTX2 loaders, the Basis transcoder and a
# handwriting font into <site>/vendor and <site>/fonts, so the site works offline with no build step.
# usage: bash fetch_vendor.sh <site_dir>
set -e
SITE="$1"; V=0.182.0; B=https://cdn.jsdelivr.net/npm/three@$V
A="$SITE/vendor/three/addons"; mkdir -p "$A/loaders" "$A/utils" "$A/libs/basis" "$A/math" "$SITE/fonts"
curl -sSfL -o "$SITE/vendor/three/three.module.js" $B/build/three.module.js
curl -sSfL -o "$SITE/vendor/three/three.core.js"   $B/build/three.core.js
for f in loaders/GLTFLoader.js loaders/KTX2Loader.js utils/BufferGeometryUtils.js utils/WorkerPool.js \
         libs/ktx-parse.module.js libs/zstddec.module.js libs/basis/basis_transcoder.js libs/basis/basis_transcoder.wasm math/ColorSpaces.js; do
  curl -sSfL -o "$A/$f" "$B/examples/jsm/$f"
done
curl -sSfL -o "$SITE/fonts/PatrickHand-Regular.ttf" https://github.com/google/fonts/raw/main/ofl/patrickhand/PatrickHand-Regular.ttf
curl -sSfL -o "$SITE/fonts/OFL.txt" https://github.com/google/fonts/raw/main/ofl/patrickhand/OFL.txt
echo "vendor ready in $SITE"
