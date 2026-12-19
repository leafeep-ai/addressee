# Changelog

All notable changes to this project are recorded here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project follows
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.0] - 2026-12-19

First public release.

### Added

- `Router`: rules first, then one judge call, then a fallback. Sync `route()` and async `aroute()`.
- Value types `Agent`, `Message`, `Thread`, `Decision` and `Turn`.
- Default rules `direct`, `mentioned`, `agents_stay_out`, `not_engaged` and `muted`, plus the opt-in `sole_candidate`.
- `Prompt`, `Example` and `Ask`: a provider-neutral question with a cacheable half, a JSON Schema, a plain-text hint and a lenient reply parser.
- Fallbacks `last_speaker` and `stay_quiet`.
- Recipes in `examples/` and a 46-case labeled eval set in `evals/`.

[0.1.0]: https://github.com/leafeep-ai/addressee/releases/tag/v0.1.0
