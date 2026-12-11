#!/usr/bin/env bash
# One-time tool setup. Everything goes to G:\CDriveOffload\tools (never C:). Safe to re-run.
set -e
T=/g/CDriveOffload/tools; mkdir -p "$T"; cd "$T"
if [ ! -x "$T/blender-4.5.17-windows-x64/blender.exe" ]; then
  echo "downloading Blender 4.5.17 LTS portable (~400 MB)..."
  curl -sSL -o blender.zip https://download.blender.org/release/Blender4.5/blender-4.5.17-windows-x64.zip
  unzip -q blender.zip && rm blender.zip
fi
if [ ! -x "$T/basisu/basisu.exe" ]; then
  mkdir -p basisu && cd basisu
  curl -sSL -o b.zip https://github.com/BinomialLLC/basis_universal/releases/download/1.16.3/basisu_1_16_3.zip
  unzip -q -o b.zip && rm b.zip && cd ..
fi
python -c "import PIL, numpy; print('Pillow', PIL.__version__, 'numpy', numpy.__version__)"
"$T/blender-4.5.17-windows-x64/blender.exe" -b --factory-startup --python-expr "import bpy;print('Blender', bpy.app.version_string)" 2>/dev/null | grep Blender
"$T/basisu/basisu.exe" 2>&1 | head -1
