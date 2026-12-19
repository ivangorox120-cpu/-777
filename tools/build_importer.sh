#!/usr/bin/env bash
# Linux x86_64 CLI. The separate prebuilt Android NativeAOT library is left intact.
set -euo pipefail
src="$(realpath "${1:?source tree}")"
dst="$(realpath -m "${2:?output directory}")"
mkdir -p "$dst"
# Patch a scratch copy of the exact source commit. Leave checkout and Android NativeAOT intact.
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
stage="$(mktemp -d)"
trap 'rm -rf -- "$stage"' EXIT
git -C "$src" archive HEAD Importer Directory.Build.props | tar -xf - -C "$stage"
patch -d "$stage" -p1 --fuzz=0 --batch --forward < "$here/importer-cli.patch"
patch -d "$stage" -p1 --fuzz=0 --batch --forward < "$here/importer-linux.patch"
cp "$here/LinuxMedia.cs" "$stage/Importer/"
dotnet publish "$stage/Importer/Importer.csproj" -c Release -o "$dst" -p:UseAppHost=false -p:DebugType=none
cp "$here/importer-cli.patch" "$here/importer-linux.patch" "$here/LinuxMedia.cs" "$dst/"
printf '%s\n' 'GusiGame Linux CLI changes to Importer/Import.cs: added --help and an empty path check. See importer-cli.patch. Video.cs now calls system FFmpeg (/usr/bin/ffmpeg with libx264) on Linux. See importer-linux.patch and LinuxMedia.cs.' > "$dst/CHANGES.txt"
dotnet "$dst/RefluxImporter.dll" --help </dev/null > "$stage/help"
grep -q 'Usage: dotnet RefluxImporter.dll' "$stage/help"
rc=0
dotnet "$dst/RefluxImporter.dll" --no-update-check </dev/null > "$stage/empty" || rc=$?
test "$rc" = 1
grep -q 'That folder' "$stage/empty"
echo 'OK: CLI help and empty input'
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
