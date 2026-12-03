#!/usr/bin/env bash
# [INPUT] Compiled APK, SDK tools and pinned release certificate digest. [OUTPUT] Verified certificate, ID, ABI and version.
# [POS] Android build gate. [PROTOCOL]: Update this header on change, then check AGENTS.md
set -euo pipefail
shopt -s nullglob
apk=(dist/*.apk)
[[ ${#apk[@]} == 1 ]]
tools=$(find "$ANDROID_SDK_ROOT/build-tools" -mindepth 1 -maxdepth 1 -type d | sort -V | tail -1)
certificate=$(jq -er '.android.signingCertificateSha256 | select(test("^[0-9a-f]{64}$"))' customization/config/branding.json)
signatures=$("$tools/apksigner" verify --verbose --print-certs "${apk[0]}")
printf '%s\n' "$signatures"
actual=$(sed -nE 's/^(Signer #[0-9]+ |V[0-9.]+ Signer: )certificate SHA-256 digest: ([0-9a-f]{64})$/\2/p' <<<"$signatures" | sort -u)
if [[ "$actual" != "$certificate" ]]; then
  echo 'APK certificate differs from the pinned Android release certificate' >&2
  exit 1
fi
"$tools/aapt" dump badging "${apk[0]}" > "$RUNNER_TEMP/badging"
expected=$(sed -n 's/.*applicationId = "\([^"]*\)".*/\1/p' android/app/build.gradle.kts)
grep -F "package: name='$expected' versionCode='$GITHUB_RUN_NUMBER' versionName='$VERSION'" "$RUNNER_TEMP/badging"
if [[ "$APK_ARCH" == arm64 ]]; then
  grep -Fx "native-code: 'arm64-v8a'" "$RUNNER_TEMP/badging"
else
  for abi in arm64-v8a armeabi-v7a x86_64; do grep '^native-code:' "$RUNNER_TEMP/badging" | grep -F "'$abi'"; done
fi
