# Build scripts

Parent: ../AGENTS.md

- plan.py resolves build identity and records changes since the previous release in the same channel.
- prepare.py verifies the source contracts, applies patches, invokes the adapters and assembles corresponding source.
- identity.py applies platform identities, display settings and configured links.
- assets.py prepares the original avatar for the upstream resource generator.
- updates.py binds the updater to the CDN and displays release notes for versions newer than the installed version.
- validate.py checks the local overlay.
- linux.py adapts the DEB TUN permissions and checks the packaged core.
- signing.py configures Android signing inside the runner.
- check-apk.sh checks the packaged APK identity, architecture and signature.
- check-installer.ps1 installs, launches and uninstalls the Windows package on the runner.
- stage.py names each verified installer.
- manifest.py indexes packages, hashes and release history in the update manifest.
- release.sh publishes installers and release notes, then advances the beta pointer.

[PROTOCOL]: Update this header on change, then check AGENTS.md
