# Changelog

## [2.4.0] - 2024-10-01
### Added
- New batch processing mode for large datasets
- Health check endpoint at `/health`

### Fixed
- Memory leak in long-running CSV parser
- Incorrect timezone handling in date fields

### Changed
- Upgraded database driver to v4.2
- Improved error messages for validation failures
