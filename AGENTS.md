# Project boundaries

The desktop reference at `C:\Users\Hamee\Downloads\Project_Lab\Project-Lab-Pharmacy-Management-System` is strictly read-only. Never execute its Python modules, modify its Git state, install there, or open its database for writing. Never use its live database for this web application. All dependencies, caches, databases, generated files and test artifacts belong in this repository or its isolated runtime.

## Ownership and gates

- `khalis_dawa_developer`: application, migrations, developer tests, architecture and setup documentation.
- `khalis_dawa_verifier`: independent tests and acceptance evidence under `verification/`.
- Coordinator: original-project baseline and preservation scripts under `protection/` and coordination records.
- Exactly two agents. No additional agents. Developer must obtain explicit verifier approval before starting the next milestone. Record rejections, corrections and approvals. Never equate written code with verified functionality.

## Engineering

Keep secrets and real patient records out of fixtures and Git. Bind locally until deployment is requested. Enforce server-side authorization and atomic inventory mutations. Use centralized English/Hungarian/Arabic translations. Never weaken tests to hide defects. Keep implementation changes scoped and preserve user edits.

Document exact installation, startup, test and production build commands in README as tooling is selected. Use independent disposable databases for tests and synthetic example data only in designated development environments.
