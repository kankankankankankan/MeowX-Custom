# Build scripts

Parent: ../AGENTS.md

- plan.py resolves the tag, SHA, input fingerprint and channel.
- prepare.py verifies the source contracts, applies patches, invokes the adapters and assembles corresponding source.
- identity.py applies platform identities, display settings and configured links.
- assets.py prepares the original avatar for the upstream resource generator.
- updates.py binds the existing updater to the release channel, CDN origin and trusted package paths.
- validate.py checks the local overlay.
- linux.py adapts the DEB TUN permissions and checks the packaged core.
- signing.py configures Android signing inside the runner.
- check-apk.sh checks the packaged APK identity, architecture and signature.
- check-installer.ps1 installs, launches and uninstalls the Windows package on the runner.
- stage.py names each verified installer.
- manifest.py indexes packages and calculates byte counts and hashes.
- release.sh publishes the complete asset set and advances the beta pointer.

[PROTOCOL]: Update this header on change, then check AGENTS.md
