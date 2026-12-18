| ID | Type | Title | Priority | Version | Status | Notes |
|----|------|-------|----------|---------|--------|-------|
| U-001 | feature | Compile one source file into an offline web app | P1 | 0.2.0 | done | 32 checks in isolated Linux, plus five Chromium scenarios. No packages needed for compilation. |

## Roadmap
- 0.3: general conditionals with explicit implicit-flow checks; multiple-screen prototype only after navigation is designed.
- 0.4: typed form/state primitives with explicit storage capabilities and isolated validation.
- Later: native target, emulator/physical acceptance and independent security review.

| ID | Type | Title | Priority | Version | Status | Notes |
|----|------|-------|----------|---------|--------|-------|
| U-002 | feature | Notes form, two views, and explicit local storage | P1 | 0.3.0 | done | 43 local checks and 9 browser scenarios across three engines. |
| U-003 | feature | Single source to server-rendered form and scoped HTTP service | P1 | 0.4.0 | done | 56 automated checks and 2 end-to-end browser runs. |
| U-004 | feature | Visual editor with local autosave and canonical export | P1 | 0.5.0 | done | 59 tests and 4 compiled-export browser flows. |
| U-005 | feature | Durable local records and verified audit/restore | P1 | 0.6.0 | done | 70 tests, two engine flows, plus actual process restart and verified backup restore. |

## 0.7.0 — private proposal acceptance, offline fixture
- Added fixed compiler/reviewer workflow for one operator-approved field label, four attempts maximum and protected title/role labels.
- 76 Python tests passed; deterministic fixture outcome 0→1, accepted attempt 4, 12 loopback checks each on baseline and candidate.
- No model invocation, public distribution, deployment, or generic optimization claim; no improvement means no new build.

## 0.8.0 — machine-readable intent contract, constrained private fixture
- Arabic example brief, documented assumptions, open-question stop, canonical approval digest, and artifact digest.
- Local gate returned per-candidate action codes and fixed remediation messages; the fourth candidate won (0→1).
- 82 tests: retained 76 and added 6 for digest/feedback, no approval, unresolved ambiguity, changes after confirmation, rejected deployment scope, duplicate keys.

## 0.8.1 — compiler-owned loopback policy
- Optional compatible policy declaration; verified direct compile requires it, unsupported policy literals fail in both modes before output.
- Contract-selected proposals use strict compiler mode; legacy source remains compatible and loopback-only.
- 84 checks passed including direct CLI refusal and byte-identical legacy/declared fixed runtime.
