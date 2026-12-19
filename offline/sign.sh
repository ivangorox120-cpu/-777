#!/usr/bin/env bash
set -euo pipefail
umask 077
out="$1"
work="$2"
test ! -e "$out"
test -e "$work/game-raw.apk"
zipalign -P 16 -f 4 "$work/game-raw.apk" "$work/game-aligned.apk"
rm -- "$work/game-raw.apk"
export GG_PASS
GG_PASS="$(python3 -c 'import secrets; print(secrets.token_hex(24))')"
key="$(mktemp -d "$work/key.XXXXXXXX")"
trap 'rm -f -- "$key/game.p12"; rmdir -- "$key"' EXIT
keytool -genkeypair -noprompt -keystore "$key/game.p12" -alias localgame -storetype PKCS12 -storepass:env GG_PASS -keyalg RSA -keysize 3072 -validity 3650 -dname "CN=Offline Personal Build,O=GusiGame"
apksigner sign --ks "$key/game.p12" --ks-key-alias localgame --ks-pass env:GG_PASS --key-pass env:GG_PASS --v4-signing-enabled false --out "$out" "$work/game-aligned.apk"
unset GG_PASS
zipalign -c -P 16 4 "$out"
apksigner verify --verbose --print-certs "$out" >"$work/signature.txt"
grep -E 'v3 scheme|certificate SHA-256' "$work/signature.txt"
aapt2 dump badging "$out" >"$work/badging.txt"
grep -E '^package: |^application-label:|^launchable-activity:|^native-code:' "$work/badging.txt"
aapt2 dump xmltree "$out" --file AndroidManifest.xml >"$work/manifest.txt"
grep 'debuggable' "$work/manifest.txt"
sha256sum "$out"
rm -- "$work/game-aligned.apk"
