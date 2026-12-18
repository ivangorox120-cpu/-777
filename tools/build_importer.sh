#!/usr/bin/env bash
# Linux x86_64 CLI. The separate prebuilt Android NativeAOT library is left intact.
set -euo pipefail
src="$(realpath "${1:?source tree}")"
dst="$(realpath -m "${2:?output directory}")"
mkdir -p "$dst"
dotnet publish "$src/Importer/Importer.csproj" -c Release -o "$dst" -p:UseAppHost=false -p:DebugType=none
(
  cd "$src/native"
  g++ -O3 -std=c++17 -fPIC -shared -fvisibility=hidden -msse4.1 -DNDEBUG \
    -DASTCENC_SSE=41 -DASTCENC_NEON=0 -DASTCENC_SVE=0 -DASTCENC_AVX=0 \
    -DASTCENC_POPCNT=0 -DASTCENC_F16C=0 reflux_astc.cpp astcenc/Source/astcenc_*.cpp \
    -o "$dst/libreflux_astc.so"
)
cp "$src/LICENSE" "$src/THIRD_PARTY_NOTICES.md" "$src/README.md" "$dst/"
cp "$src/native/astcenc/LICENSE.txt" "$dst/LICENSE-astc-encoder.txt"
git -C "$src" rev-parse HEAD > "$dst/SOURCE_COMMIT.txt"
test -s "$dst/RefluxImporter.dll"
python3 - "$dst" <<'PY'
import ctypes as c, pathlib, sys
lib = c.CDLL(str(pathlib.Path(sys.argv[1]) / 'libreflux_astc.so'))
encode = lib.reflux_astc_encode
encode.argtypes = [c.c_void_p, c.c_int, c.c_int, c.c_int, c.c_int, c.c_void_p, c.c_int64]
for block in (4, 6):
    out = c.create_string_buffer(16)
    rc = encode(bytes([10, 70, 220, 255])*block**2, block, block, block, 1, out, 16)
    if rc or not any(out.raw):
        raise SystemExit(f'ASTC {block}x{block} failed: {rc}')
print('OK: ASTC 4x4 + 6x6')
PY
