# AI Code 0.8.1
**Concept and project attribution: Fadel Alkanjo (فاضل كنجو).** No claim of a filed patent or certified security.

AI Code is an experimental programming language with a Dart-inspired syntax, a Python 3.12 parsing/type-checking front end and an in-process AST interpreter. It is not Dart or Flutter, native machine code or WebAssembly. No third-party packages are required.

```sh
python aicode.py check examples/hello.aic
python aicode.py run examples/hello.aic
python aicode.py run examples/denied.aic
python -m unittest -v
```

Expected: the valid example prints a greeting and `26`. The rejected example exits 2 with `E_SECRET_OUTPUT`, and prints no data to standard output.

- Types: `int` (signed 64-bit arithmetic), `text`, `bool`, and each type's `secret` counterpart. No implicit narrowing from secret to public. Public values may flow into a secret variable.
- Syntax: typed functions, immutable `final` variables, `return`, `print`, calls to earlier declared functions, and ordinary arithmetic and text concatenation. Entry point is `void main()`.
- Security scope: entire program statically checked before execution; typed labels propagate through assignment, operations, calls and returns. There is no host bridge, dynamic evaluation, declassification, branch or loop in this version. No guest network, file or shell primitives. Limits for source, syntax, output and runtime budget. This is not a formal security proof, side-channel defence, operating-system sandbox or production release.
- Linux lab: `sh lab.sh` runs the same suite in a separate **Linux network namespace** where supported. This is network isolation, not filesystem or kernel isolation. See `docs/linux-isolation-log.txt`. macOS and mobile execution not tested.

## 0.2.0: the offline Web UI profile

A seven-line `examples/focus.aic` defines the entire first screen. Build from the command line in one step:

```sh
python build_web.py examples/focus.aic focus.html
```

Open that HTML in a browser; no server, Flutter, JavaScript package installer, or internet connection is required for the generated page. The compiler needs Python 3.10+. The output does not overwrite an existing file. The preview is included at `preview/focus.html`. Direction is selected by the `locale` declaration; the author's labels are kept verbatim, as text. Values are transient and reset on reload. The Web UI profile accepts only public literals and bounded numeric actions; it does not yet run core language functions in the browser. The generated HTML is not a PWA or APK/iOS app. No account, persistent storage or network capabilities are included. Source uses only synthetic values.

Evidence: `docs/v0.2-linux-tests.txt` (32/32) and `docs/v0.2-browser-tests.txt` (five scenarios in Chromium, desktop and mobile-size viewports, not physical devices). Playwright is optional for retesting, not needed by the compiler or preview.

## 0.3.0: notes, navigation, and storage opt-in

```sh
python build_web.py examples/notes.aic notes.html
```

One AI Code file, seven lines. The generated document is 6,349 bytes (2,833 gzip bytes measured), with no external dependency or service. Use an isolated local HTTP origin for reproducible storage; persistence of pages opened directly as local files varies by browser. Compile and then run this from the directory containing only the compiled demo, using loopback (not a shared server):

```sh
python -m http.server 8787 --bind 127.0.0.1
```

Visit `http://127.0.0.1:8787/notes.html`. The included `preview/notes.html` is identical to a clean build of the example. Do not use actual sensitive notes in this prototype. Browser-local storage is plain text, limited to 40 entries of up to 240 characters; scoped by origin plus the explicitly declared namespace. Same-origin code can access this storage. It does not sync and multi-tab writes have not been tested. An invalid/unavailable store is preserved, not overwritten. Inputs are rendered as text rather than evaluated as code. The static page uses a restrictive Content Security Policy with hashes for the built-in script/style, and no external scripts, network or arbitrary capabilities.

Measured comparison for this example only: one source file, seven lines, one standard-library Python compilation command, zero project packages to install, no Flutter project. This is not a feature-for-feature or usability study. 43 tests passed inside a separate Linux network namespace. The notes flow passed 9 real-engine checks with Chromium 156, Firefox 153 and WebKit 26.5, each with 320px mobile, 390px mobile, and 1366px desktop viewports. WebKit Linux is not Safari on a physical iPhone. Loopback was required for initial page load and reload in the lab; saves/navigation were exercised offline after load. No native app, emulator or physical device accepted. Tests cover defined controls, not all attacks or browsers.

## Private 0.4 lab: one source, UI plus server

```sh
python build_fullstack.py examples/service.aic my-service.py
python my-service.py --lab
```

The five-line service profile emits a **standalone Python server** serving an Arabic form, per-user/office list, and approval controls. The browser renders HTML and submits ordinary generated same-origin forms; no browser JS/API client is required or handwritten by the app author. The server sees only fictional actors and owns authorization. A same-office reviewer can approve; another office sees no record. An applicant can see their own requests and status. Repeated submission and approval are idempotent; manual audit uses generated request IDs and actor/action, not titles or secrets.

The lab binds only to IPv4 loopback and requires a separate random single-use code (printed locally) per simulated actor. Sessions expire, mutations enforce strict origin and per-session token checks, SQL is parameterized, and generated HTML escapes data. Same-origin referrer policy preserves legitimate browser form origin; no cross-origin disclosure is needed. The lab database is in memory; restart discards all records and sessions. This is **not** production identity, TLS, durable audit or an Internet server. The visual drag-and-drop editor is not implemented in 0.4.

Checks: 56 pass in the local Python workflow, plus actual Chromium and WebKit loopback UI flows; no mobile native or third-party environment used. Reference app attribution: Fadel Alkanjo (فاضل كنجو).

## Private 0.5 visual studio

The standalone offline editor at `preview/private-studio.html` can be opened in a browser. For reliable autosave across sessions, serve it on its own loopback origin as described for 0.3; file-origin storage varies. Add the screen, field and two role cards by tap, keyboard, or desktop drag, edit their labels, and download `service.aic`. The editor previews a static layout; it does not start the server. Compile that .aic file via `build_fullstack.py` to run the private lab. A saved invalid draft cannot be exported as valid code. Malformed prior browser storage is not silently overwritten; its current session can still export. Browser-local storage is not encrypted and is not for secrets.

The editor is a constrained authoring surface; the server profile owns roles and authorization regardless of editor labels. Measured: 59 unit/integration tests; four desktop/touch/keyboard flows across three Linux browser engines with autosave, valid export, and successful compiler round-trip. No physical mobile device, on-device compiler, deployment, or arbitrary block programming.

## Private 0.6: restart, review record and verification

```sh
python build_fullstack.py examples/service.aic generated-local.py
python generated-local.py --lab --state-dir ./synthetic-state
python generated-local.py --lab --state-dir ./synthetic-state --write-checkpoint ./separate-checkpoint.json
python generated-local.py --lab --state-dir ./synthetic-state --expected-checkpoint ./separate-checkpoint.json --check-only
```

Run the checkpoint commands separately, against synthetic data, with the service stopped for a cold backup. Startup without a state directory is still temporary. Database and key are created privately in the state directory; never share the key or a state backup. With a protected key, audit links and authenticated record fingerprints identify unauthorized local changes. The journal logs **records returned to authorised accounts**, not whether a human actually read them. This is not a claim to log all rejected requests. Mutations and entries commit together. A checkpoint retained separately can reveal a history truncated before that checkpoint; a valid chain alone does not detect a valid-prefix rollback. Keeping both state and checkpoint together under a single attacker defeats this separation. Key custody, independent audit store, recovery policies, concurrency, real identity, TLS and a production service are not implemented or independently certified. A cold-copy recovery in the lab is not a resilient production backup process.

Evidence: 70 automated checks; two browser workflows and an actual abrupt process stop, restart and wrong-session rejection, plus cold-copy restoration verified against a checkpoint. Data was synthetic; no organisational integration or hosting.

## Private 0.7: offline proposal quality gate

```sh
python quality_gate.py examples/service.aic examples/quality/*.aic --target-field 'موضوع الطلب المختصر' --output ./reviewed-local.py
python -m unittest -q
```

The four included proposals are deterministic synthetic fixtures, not model output. The gate can consume locally supplied ordinary `.aic` files in order. No provider integration, autonomous proposal generation, deployment, external upload, arbitrary code patches or feedback sent to a model. This first demonstration scores a single operator-approved field label (0/1) and verifies it renders for an applicant. It protects the service title and both role labels, rejects malformed source, requires strict improvement, and reruns fixed loopback service policy tests before writing a separate new server. The baseline itself also passes this reviewer before evaluation starts. Ties or no passing proposal keep the old build; an existing output is never overwritten. Logs are bounded and contain decision codes and scores, not source, literals, filenames or tracebacks. Trust the installed compiler, reviewer, tests and local runtime; users with write access to those files are outside the threat model. This is evidence of one measured improvement, not a guarantee that all bugs are gone or that a generated app is production-ready.

Evidence: 76/76 Python checks, including 6 gate cases. The four-candidate fixture rejected three and selected the fourth (0→1), with 12/12 loopback checks on each of the baseline and selected build. See `docs/v0.7-fixture-report.json`.

## Private 0.8: intent contract for AI authoring tools

1. Give your preferred AI coding tool a natural-language brief and ask it to draft JSON using `examples/contract/confirmed-brief.json` as schema example. The synthetic Arabic brief is in `examples/contract/brief-ar.txt`. The included normalization was written for the fixture, not produced by a model call.
2. Run `python app_contract.py inspect <brief.json>` locally. Review the intent, assumptions, open questions and precise requirement in its JSON. Resolve questions before approving; an open question blocks the gate even with a matching digest.
3. An authorized operator copies the verified digest after reviewing the exact contract. Ask the authoring tool to submit only proposal `.aic` files. Keep compiler, reviewer, baseline, approval command and final promotion under operator control, outside the tool's write/control boundary. A digest freezes content; it is not an identity credential or proof a human clicked approve. A tool allowed to invoke the gate with a supplied approval directly could bypass human review.
4. Run `python app_contract.py gate <brief.json> examples/service.aic <proposal1.aic> [proposal2.aic ...] --approved-sha256 <reviewed-digest> --output ./reviewed-local.py`. The machine-readable decision codes and fixed next actions can be fed back to the tool. Send only fields you intend to disclose; inspect includes the brief, gate feedback omits brief strings. The report binds the approved brief hash and selected artifact hash. Limit: four candidates per run, within the existing trusted operator-controlled invocation; no automatic retries across runs.
5. Check the result, not the mere existence of a digest. No promotion or deployment happens here. Only one service-field label may change; unsupported product features must not be claimed as validated. Open questions are surfaced by the brief authoring process, not inferred automatically from natural language by this validator.

Observed: 82 Python tests; local fixture selected proposal 4, with score 0→1 and 12/12 checks each on baseline and candidate. No external provider, uploads or deployment.

## Private 0.8.1: compiler-owned policy

Declare `policy "loopback-only";` after the reviewer declaration inside the service. The policy is a built-in compiler rule, not a custom policy engine: any other policy literal is rejected before code generation; the only permitted server binding is 127.0.0.1. The direct verified compile path is `python build_fullstack.py examples/contract/service-policy.aic ./local.py --require-policy`. The verified path rejects omission, and contracted acceptance now invokes this same strict compiler path for proposals. Direct legacy builds without the declaration still work and still emit the identical loopback-only runtime; a weakening declaration is rejected even in legacy mode. No two-approver or arbitrary policy language is implemented.
