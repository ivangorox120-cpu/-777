#!/usr/bin/env bash
# GitHub runner. Use verified Linux tools. Never execute content from an input APK.
set -euo pipefail
: "${APK_URL:?Missing release APK URL}" "${GITHUB_PATH:?}" "${GITHUB_ENV:?}" "${ANDROID_HOME:?}"
if ! [[ "$APK_URL" =~ ^https://github\.com/[A-Za-z0-9._-]+/[A-Za-z0-9._-]+/releases/download/[A-Za-z0-9._+-]+/[A-Za-z0-9._+-]+\.apk$ ]]; then
  echo 'Use a direct HTTPS GitHub release URL for the approved APK.' >&2
  exit 2
fi
fetch() {
  local url="$1" out="$2" digest="${3:-}"
  curl --proto '=https' --proto-redir '=https' -fLsS --retry 3 --max-time 300 --max-filesize 180000000 -o "$out" -- "$url"
  if [[ -n "$digest" ]]; then
    printf '%s  %s\n' "$digest" "$out" | sha256sum --check -
  fi
}
mkdir -p .work
fetch "$APK_URL" .work/base.apk
version="$(PYTHONPATH=tools python3 -c 'from patch_apk import release_version; print(release_version(".work/base.apk"))')"
printf 'PLAYER_VERSION=%s\n' "$version" >> "$GITHUB_ENV"
echo "Verified official release $version"
fetch https://github.com/iBotPeaches/Apktool/releases/download/v3.0.3/apktool_3.0.3.jar .work/apktool.jar dbf930b076c6b9be08d57c449cacefc3bdd6b71ebd59b3066fc0e1f5b14f9423
fetch https://github.com/trumank/repak/releases/download/v0.2.3/repak_cli-x86_64-unknown-linux-gnu.tar.xz .work/repak.tar.xz 933bdb8e26f34e8fd70ea50201efca39df041de58aa83b1cd6eb83da124a2046
tar -xJf .work/repak.tar.xz -C .work --strip-components=1 repak_cli-x86_64-unknown-linux-gnu/repak
printf '%s\n' 'fce30661c951ce56fd2507a44a1e03637e3ea06a1b7cc8035bd62c0b37dd9457  .work/repak' | sha256sum --check -
bt="$ANDROID_HOME/build-tools/36.0.0"
if [[ ! -x "$bt/zipalign" ]]; then
  "$ANDROID_HOME/cmdline-tools/latest/bin/sdkmanager" "build-tools;36.0.0"
fi
for tool in apksigner zipalign aapt2 dexdump; do test -x "$bt/$tool"; done
printf '%s\n' "$bt" "$PWD/.work" >> "$GITHUB_PATH"
printf 'APKTOOL_JAR=%s\n' "$PWD/.work/apktool.jar" >> "$GITHUB_ENV"

