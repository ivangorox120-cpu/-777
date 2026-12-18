#!/usr/bin/env bash
# GitHub runner. Use verified Linux tools. Never execute content from an input APK.
set -euo pipefail
: "${APK_URL:?Missing release APK URL}" "${GITHUB_PATH:?}" "${GITHUB_ENV:?}" "${ANDROID_HOME:?}"
if ! [[ "$APK_URL" =~ ^https://github\.com/[A-Za-z0-9._-]+/[A-Za-z0-9._-]+/releases/download/[A-Za-z0-9._+-]+/[A-Za-z0-9._+-]+\.apk$ ]]; then
  echo 'Use a direct HTTPS GitHub release URL for the approved APK.' >&2
  exit 2
fi
# Only official, known assets have a fallback. Both endpoints serve the same
# release, and the same SHA-256 checks run after both download paths.
fetch() {
  local url="$1" out="$2" digest="$3" alternate="$4"
  local -a opts=(--proto '=https' --proto-redir '=https' -fLsS
    --connect-timeout 15 --retry 3 --retry-all-errors --retry-max-time 75
    --max-time 300 --max-filesize 180000000 --remove-on-error)
  echo "Downloading ${out##*/}"
  if ! curl "${opts[@]}" -o "$out.part" -- "$url"; then
    [[ -n "$alternate" ]] || return 1
    echo "Retrying the same release asset via the GitHub API"
    curl "${opts[@]}" -H 'Accept: application/octet-stream' -o "$out.part" -- "https://api.github.com/repos/$alternate"
  fi
  if [[ -n "$digest" ]]; then
    printf '%s  %s\n' "$digest" "$out.part" | sha256sum --check -
  fi
  mv -- "$out.part" "$out"
}
mkdir -p .work
fallback=''
case "$APK_URL" in
  https://github.com/Hector6729/reflux-player/releases/download/v0.2.2/RefluxPlayer-0.2.2-android.apk) fallback=902452033 ;;
  https://github.com/Hector6729/reflux-player/releases/download/v0.2.1/RefluxPlayer-0.2.1-android.apk) fallback=901193701 ;;
  https://github.com/Hector6729/reflux-player/releases/download/v0.2.0/RefluxPlayer-0.2.0-android.apk) fallback=894601673 ;;
  https://github.com/Hector6729/reflux-player/releases/download/v0.1.3/RefluxPlayer-0.1.3-android.apk) fallback=891545624 ;;
  https://github.com/Hector6729/reflux-player/releases/download/v0.1.2/RefluxPlayer-0.1.2-android.apk) fallback=891294223 ;;
esac
if [[ -n "$fallback" ]]; then
  fallback="Hector6729/reflux-player/releases/assets/$fallback"
fi
fetch "$APK_URL" .work/base.apk '' "$fallback"
version="$(PYTHONPATH=tools python3 -c 'from patch_apk import release_version; print(release_version(".work/base.apk"))')"
printf 'PLAYER_VERSION=%s\n' "$version" >> "$GITHUB_ENV"
echo "Verified official release $version"
fetch https://github.com/iBotPeaches/Apktool/releases/download/v3.0.3/apktool_3.0.3.jar .work/apktool.jar dbf930b076c6b9be08d57c449cacefc3bdd6b71ebd59b3066fc0e1f5b14f9423 iBotPeaches/Apktool/releases/assets/483349654
fetch https://github.com/trumank/repak/releases/download/v0.2.3/repak_cli-x86_64-unknown-linux-gnu.tar.xz .work/repak.tar.xz 933bdb8e26f34e8fd70ea50201efca39df041de58aa83b1cd6eb83da124a2046 trumank/repak/releases/assets/335387784
tar -xJf .work/repak.tar.xz -C .work --strip-components=1 repak_cli-x86_64-unknown-linux-gnu/repak
printf '%s\n' 'fce30661c951ce56fd2507a44a1e03637e3ea06a1b7cc8035bd62c0b37dd9457  .work/repak' | sha256sum --check -
bt="$ANDROID_HOME/build-tools/36.0.0"
if [[ ! -x "$bt/zipalign" ]]; then
  "$ANDROID_HOME/cmdline-tools/latest/bin/sdkmanager" "build-tools;36.0.0"
fi
for tool in apksigner zipalign aapt2 dexdump; do test -x "$bt/$tool"; done
printf '%s\n' "$bt" "$PWD/.work" >> "$GITHUB_PATH"
printf 'APKTOOL_JAR=%s\n' "$PWD/.work/apktool.jar" >> "$GITHUB_ENV"

