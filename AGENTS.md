# MeowX-Custom

MeowX personal-brand build overlay for `mmwx-group/meowC`. The repository contains configuration, asset generation, compatibility checks and GitHub Actions. The upstream Flutter application is fetched at build time.

## Modules

- `.github/workflows/`: CI and scheduled build orchestration.
- `branding/`: original user-owned logo and generated platform assets.
- `config/`: brand, package and update-channel settings.
- `scripts/`: deterministic source preparation, asset, manifest and release gates.
- `patches/`: minimal reviewed upstream patches.
- `licenses/`: third-party notices required by redistributed files.

[PROTOCOL]: Update this header on change, then check AGENTS.md
