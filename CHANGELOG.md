# Changelog

One section per version, newest first. Each version has a matching `vX.Y.Z` tag.

## 1.1.0 - 2027-01-01
### Added
- One block per machine on the dashboard (#57).
- History of each machine as charts: temperature, CPU, RAM and latency (#58).
- Unit tests and CI (#41).
### Changed
- The project and its documentation are in English (#61).
- Update the remote machines too: the `host` column is added to the database on first start, and older collectors appear as "Remote machine".
### Fixed
- The dashboard no longer answers with a 500 error, and the remote collector no longer crashes (#41).
- FastAPI installs again: opentelemetry-api is pinned to a compatible version.

## 1.0.1 - 2026-10-28
- Maintenance release.

## 1.0.0 - 2026-10-28
- First release.
