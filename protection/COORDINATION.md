# Development coordination

Original desktop: `C:\Users\Hamee\Downloads\Project_Lab\Project-Lab-Pharmacy-Management-System`

Independent web: `C:\Users\Hamee\Downloads\Project_Lab\KhalisDawa-Web`

## Agents

- khalis_dawa_developer: 01a2243d-adaf-7172-b531-32b3a09a2886 (tool nickname Galileo).
- khalis_dawa_verifier: 01a2243d-b079-7750-9dff-2fdb6c598a8e (tool nickname Euler).

## Protection baseline

Captured before development in baseline.json: 64 relevant files including source, tests, assets and databases. Dependency, build, cache and Git-internal directories excluded explicitly in snapshot metadata. Git status contained one existing untracked backup database; it must remain untouched. No original Python code is to be executed or imported.

Run `powershell -ExecutionPolicy Bypass -File protection/verify.ps1` for the final comparison. A concurrent user change must be reported, never reverted.

## Acceptance protocol

Developer implements one logical milestone, reports initial test evidence, then waits for verifier approval. Verifier may prepare upcoming acceptance scenarios in parallel but cannot waive failed requirements. Approval and rejection evidence belongs in verification/. Coordinator does not substitute its own approval for verifier acceptance. Final completion requires all parity items and integrated acceptance, not merely milestone completion.

## Checkpoint

Baseline recorded and independent Git initialized. Architecture inspection underway. No features approved yet.
