# Coordinator integration gates

These are required evidence, not claims of completion. Independent verifier decisions live under verification/.

## Original project isolation

- No original database or credentials in development fixtures.
- Local-only server binding and independent configuration/database paths.
- Dependency caches, uploaded files, backups and test artifacts remain within the new project.
- Run preservation check at milestones and final acceptance. Do not revert external/user edits if detected.

## Web-specific risks to test

- Session revocation after logout, password changes and disabling a user; protect last administrator.
- CSRF protection for all cookie-authenticated mutations, including uploads and restore.
- Backend role checks and object-level restrictions; hiding buttons is not authorization.
- Bounded uploads and workbook validation, including compressed size hazards and formula cells.
- Financial values validated as finite, nonnegative exact decimal amounts; backend calculates totals.
- Concurrent stock changes and duplicate request retries cannot oversell, double-receive or double-refund.
- User identity comes from authenticated sessions, never request body actor/role fields.
- Sensitive patient details absent from telemetry, logs, fixtures and unsafe error responses.
- Database restore cannot accept arbitrary uploaded SQL/schema or bypass user/session protections.
- External workbook IDs and conflicting histories cannot silently corrupt local relationships.
- User-provided strings rendered as text, including exported spreadsheet values; never execute formulas from product/customer fields.

## Browser evidence

- Real login and persisted operations, not mocked API responses alone.
- Verify admin and pharmacist workflows and denial cases.
- Confirm progress/error states for long imports and exports; no double submission.
- Test desktop, tablet and mobile, plus Arabic RTL with readable LTR identifiers.
- Inspect screenshots, keyboard focus, overflow and interactive charts.
- Record exact commands, versions, test counts and benchmark dataset sizes.

## Final acceptance

All user-required features must map to explicit approved verifier evidence. Mark unimplemented, untested and rejected items separately. No production-readiness or completion claim based on a passing subset. Start the local app and supply URL and exact reproducible setup steps. Do not publish or push to an external service without authorization.
