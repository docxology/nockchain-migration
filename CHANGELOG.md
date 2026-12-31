# Changelog

All notable changes to `nockchain-migration` are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and
[calendar versioning](docs/guides/versioning-and-releases.md).

## [Unreleased]

## [2026.12.30] (planned)

### Changed

- Use calendar versions for development and distinguish planned editions from
  dated releases in the package, citation and manuscript metadata.
- Link the API reference to the [maintenance backlog](docs/README.md#maintenance-backlog)
  and its verification guidance.

### Fixed

- Standalone verification now checks both balances against the original
  sweep and fails closed on missing evidence. Both verification paths
  attempt to restore the v1 master after a failed legacy query.
- The wizard flags submissions without a readable ID for manual review
  and skips the acceptance query for those files.
- Correct the standalone broadcast guidance and remove the duplicate
  citation version.

## [0.1.0] - 2026-12-25

- Gated v0 → v1 P2PKH wallet migration phases, sweep reconciliation, and operator confirmation gates.
- Expanded test suite across CLI phases, wallet wrapper, and sweep parsing with 90% branch coverage CI gate.
- Completed citation/release metadata and standalone guide.
- Adopted the docxology public-repository standard documentation surfaces: guides, API reference index, verification record, compliance profile, and manuscript metadata.
- Aligned package, citation, changelog, and manuscript metadata at version `0.1.0`.
