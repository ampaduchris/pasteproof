# Build log

Append-only. Read first, written last. One row per session.

| Date | Session | Model | Effort (source) | Minutes | Tiers passed | NOT VERIFIED | PR |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-12-16 | 2.1 | Sonnet 5.5 | medium (app session record) | 7 (from the timer hook start 14:16:29Z) | V1-V6 PASS | 4 | https://github.com/ampaduchris/pasteproof/pull/2 |
| 2026-12-16 | 2.2 | Opus 5.5 | high (app session record) | 7 (from the timer hook start 14:31:54Z) | V1-V6 PASS | 3 | https://github.com/ampaduchris/pasteproof/pull/3 |
| 2026-12-16 | 2.3 | Sonnet 5.5 | medium (app session record) | 4 (from the timer hook start 14:45:17Z) | V1-V5 PASS, V6 listed | 3 | https://github.com/ampaduchris/pasteproof/pull/4 |
| 2026-12-16 | 2.4 | Sonnet 5.5 | high (app session record) | 22 (from the timer hook start 15:10:55Z) | V1-V6 PASS | 10 | https://github.com/ampaduchris/pasteproof/pull/5 |
| 2026-12-16 | 2.5 | Sonnet 5.5 | high (app session record) | 40 (from the timer hook start 15:56:23Z) | V1-V6 PASS | 9 | https://github.com/ampaduchris/pasteproof/pull/6 |
| 2026-12-16 | 2.5b | Sonnet 5.5 | high (app session record) | 55 (from the timer hook start 16:39:41Z) | V1-V6 PASS | 13 | https://github.com/ampaduchris/pasteproof/pull/7 |
| 2026-12-17 | 2.6 | Sonnet 5.5 | medium (app session record) | 735 wall clock from the timer hook start 2026-12-16T19:04:38Z, mostly waiting on the owner; active time not measured | V1-V6 PASS | 14 | https://github.com/ampaduchris/pasteproof/pull/8 |
| 2026-12-17 | 2.7 | Sonnet 5.5 | medium (app session record) | 28 (from the timer hook start 13:14:43Z) | V1-V6 PASS | 14 | https://github.com/ampaduchris/pasteproof/pull/9 |
| 2026-12-17 | 2.8 | Sonnet 5.5 | medium (not machine-verified) | 20 (from the timer hook start 14:57:15Z) | V1-V6 PASS | 17 | https://github.com/ampaduchris/pasteproof/pull/10 |
| 2026-12-17 | 2.9 | Opus 5.5 | high (app session record) | 28 (from the timer hook start 15:29:19Z) | V1-V6 PASS | 11 | https://github.com/ampaduchris/pasteproof/pull/18 |
| 2026-12-17 | 2.10 | Sonnet 5.5 | low (app session record) | 157 wall clock from the timer hook start 16:10:04Z; about 110 of them the mutation run | V1-V6 PASS | 5 | https://github.com/ampaduchris/pasteproof/pull/19 |
| 2026-12-18 | show-1 | Opus 5.5 | medium (requested; not machine-verified) | not timed | plugin validate passes; packaging tests 16 of 16; install by hand not done | 1 | https://github.com/ampaduchris/pasteproof/pull/20 |

CI Python versions chosen in session 2.1: 3.11, 3.12, 3.13. Python 3.14 not included; wheel availability for every dependency not checked. Runner: ubuntu-24.04.

Session 2.2 adopted the spec from frontload draft F4: Fable 5.2 / high, 14 Nov 2026.
