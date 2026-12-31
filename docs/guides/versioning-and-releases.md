# Versioning and releases

The development version is **2026.12.30**. Use `YYYY.MM.DD` for the first
edition of a day and append `.N` for another edition that day. The date
identifies the source revision. It does not certify a public release.

Use `pyproject.toml` as the source of truth. Keep `__version__`, the local
entry in `uv.lock`, citation and deposit metadata, and the manuscript version
aligned. While developing an edition, mark its first numbered heading in the
[changelog](../../CHANGELOG.md) as `(planned)` under `[Unreleased]` and set
`publication.release_status` to `unreleased`. Omit release dates until release.

## Historical records

The `0.1.0` changelog and citation record use 2026-12-25. The separate
[release notes](../releases/v0.1.0.md) are dated 2026-12-26. The previous
manuscript configuration recorded 2026-11-26. None of these dates applies
to the current edition. The repository standard has its own version.

## Publishing an edition

Replace the planned heading with a dated heading, record the release date
in citation and deposit metadata, set the manuscript status to `published`
and follow the [verification guide](../verification.md).

Regenerate derived docs, run tests, add release notes under
`docs/releases/`, and tag only with maintainer authorization. Never move or
delete tags or minted DOIs.
