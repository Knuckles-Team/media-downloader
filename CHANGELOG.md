# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [4.4.13] - 2026-12-03

### Added
- `list_downloads` tool: job id, source URL, status, error, completedAt and output path for each download this server has run. Records are kept in memory for the life of the process (CONN-MEDIA-DOWNLOADER-COMPETENCY-OPERATIONS-R001).

## [4.4.12] - 2026-12-03

### Changed
- Require scion-sdk 0.14.1. The server starts under the SDK's served-security profile and its owner-approval check.

## [4.4.7] - 2026-10-30

### Changed
- Require `scion-sdk>=0.6.4,<0.7.0`; `uv.lock` relocked.

## [4.4.4] - 2026-10-23

### Changed
- Requires `agent-connector-sdk>=0.4.1`; data sources are declared in code (`connector_sources`).

## [Unreleased]

### Added
-

### Changed
-

### Fixed
-

## [2.2.55] - 2026-04-29

### Added
- Initial release
