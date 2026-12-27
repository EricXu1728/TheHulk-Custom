# December 27, 2026 re-run benchmark summaries

Re-run after the `namesSuppliedByPage` / `skippedSupplied` working-tree fix.
Source revision and runtime versions unverified. Checksums use SHA-256.

- `/tmp/nec-seeded-4/necessity-summary.json` — `b580b378e91ee18fb7a97a7cbf9dd1156851c42070d097060d67cca10eeb1605`
- `/tmp/nec-stripped-4/necessity-summary.json` — `ff54efe30afb09bf463c3a273326ceba8d94f8ba05387fceeeabe30aff5f3f3b`

Note: the stripped re-run's checksum matches the morning run's
(`2026-12-27/provenance.md`), i.e. the two stripped summaries are
byte-identical — the fix changes nothing in stripped mode, which is the
expected control result (that mode never injects supplied names).