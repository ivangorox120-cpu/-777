#!/usr/bin/env bash
set -euo pipefail
umask 077
flags=()
if [[ "$GRAPHICS" == stock ]]; then
  flags+=(--stock-graphics)
elif [[ "$GRAPHICS" != optimized ]]; then
  exit 2
fi
if [[ "$SIGNING" == keystore ]]; then
  : "${ANDROID_KEYSTORE_B64:?Add ANDROID_KEYSTORE_B64}" "${ANDROID_KEY_ALIAS:?Add ANDROID_KEY_ALIAS}" "${KS_PASS:?Add KS_PASS}"
  key="$(mktemp "$RUNNER_TEMP/gusi-key.XXXXXXXX")"
  trap 'rm -f -- "$key"' EXIT
  printf '%s' "$ANDROID_KEYSTORE_B64" | base64 --decode > "$key"
  unset ANDROID_KEYSTORE_B64
  flags+=(--keystore "$key" --alias "$ANDROID_KEY_ALIAS")
elif [[ "$SIGNING" == test ]]; then
  unset ANDROID_KEYSTORE_B64 KS_PASS KEY_PASS ANDROID_KEY_ALIAS
else
  exit 2
fi
mkdir -p out
apk="RefluxPlayer-${PLAYER_VERSION:?}-GusiGame-$GRAPHICS-$SIGNING.apk"
python3 tools/patch_apk.py .work/base.apk "out/$apk" "${flags[@]}"
unset KS_PASS KEY_PASS
python3 tests/verify_apk.py .work/base.apk "out/$apk"
(cd out && sha256sum "$apk" > SHA256SUMS.txt)

