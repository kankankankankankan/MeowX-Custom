#!/usr/bin/env bash
# [INPUT] Verified artifacts and the build plan with release notes.
# [OUTPUT] GitHub Release, update manifest and beta channel pointer.
# [POS] Runs after every required job succeeds.
# [PROTOCOL]: Update this header on change, then check AGENTS.md
set -euo pipefail
plan=bundles/plan/build.json
version=$(jq -er .version "$plan")
build=$(jq -er .build "$plan")
tag=$(jq -er .tag "$plan")
channel=$(jq -er .channel "$plan")
mkdir dist
cp bundles/windows/*.exe bundles/android/*.apk bundles/android-universal/*.apk dist/
for arch in amd64 arm64; do cp "bundles/linux-$arch/"*.deb "bundles/linux-$arch/"*.AppImage dist/; done
mv bundles/source/source.tar.gz "dist/$tag-source.tar.gz"
tar -xzOf "dist/$tag-source.tar.gz" ./customization/build.json > dist/build.json
python3 scripts/manifest.py dist "$version" "$build" "$tag" "$channel" --plan "$plan"
cp LICENSE licenses/Wintun.txt dist/
(cd dist && sha256sum * > ../SHA256SUMS)
mv SHA256SUMS dist/
upref=$(jq -er .ref "$plan")
sha=$(jq -er .sha "$plan")
fingerprint=$(jq -er .fingerprint "$plan")
cat > release-notes.md <<EOF
MeowX-Custom $version ($channel), built from [mmwx-group/meowC $upref](https://github.com/mmwx-group/meowC/commit/$sha).

Windows AMD64 installer, Android ARM64 and universal APKs, and Linux AMD64/ARM64 DEB and AppImage. Android APKs use the pinned release certificate. If upgrading from an APK marked testkey, back up your settings, uninstall the old APK and install this release once. Windows binaries have no commercial Authenticode signature. The source archive includes the customized source tree, pinned proxy core, notices and build recipe.

[Upstream changes](https://github.com/mmwx-group/meowC/releases/tag/$upref) · [Build log](https://github.com/$GITHUB_REPOSITORY/actions/runs/$GITHUB_RUN_ID)

## 更新内容

$(jq -r '.notes[] | "- " + .' "$plan")

<!-- build-fingerprint=$fingerprint -->
EOF
args=(--draft --target "$GITHUB_SHA" --title "MeowX-Custom $tag" --notes-file release-notes.md)
if [[ $channel == beta ]]; then args+=(--prerelease); fi
if existing=$(gh release view "$tag" --json isDraft,targetCommitish); then
  jq -e --arg sha "$GITHUB_SHA" '.targetCommitish==$sha' <<<"$existing" >/dev/null
else
  gh release create "$tag" "${args[@]}"
fi
if [[ $(gh release view "$tag" --json isDraft --jq .isDraft) == true ]]; then
  gh release upload "$tag" dist/* --clobber
  gh release edit "$tag" --draft=false
fi
if [[ $channel == beta ]]; then
  git config user.name 'github-actions[bot]'
  git config user.email '41898282+github-actions[bot]@users.noreply.github.com'
  channel_dir="$RUNNER_TEMP/channel"
  if [[ -n $(git ls-remote --heads origin refs/heads/channels) ]]; then
    git fetch --depth=1 origin refs/heads/channels
    git worktree add --detach "$channel_dir" FETCH_HEAD
  else
    git worktree add --orphan -b channels "$channel_dir"
  fi
  mkdir -p "$channel_dir/beta"
  cp dist/latest.json "$channel_dir/beta/latest.json"
  git -C "$channel_dir" add beta/latest.json
  if ! git -C "$channel_dir" diff --cached --quiet; then
    git -C "$channel_dir" commit -m "Publish beta manifest for $tag"
    git -C "$channel_dir" push origin HEAD:refs/heads/channels
  fi
fi
