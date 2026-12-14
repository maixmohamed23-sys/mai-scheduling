# Mai Scheduling — upgrade candidate

## Run and verify
Use Python 3.12, install requirements.txt, then run `streamlit run app.py`.
Run `python tests/test_workflow.py` and `python tests/test_regression.py`.
The public demo runs without secrets. Keep the existing production demo until
this candidate has been exercised on a separate deployment.

## Private pilot
Use one trusted OIDC issuer with its own client and redirect URL. Copy the
settings structure from .streamlit/secrets.toml.example to hosting secrets.
Map the issuer's immutable subject IDs to factory IDs and roles. Put the SQLite
file on a writable persistent private volume, outside static or Git directories.
Start with one app instance, use synthetic datasets, and verify sign-in, logout,
persistence across restart, and cross-factory denial through two accounts before
accepting production data. Treat approved schedules as planning records.

## Welcome media
Place an owned or licensed muted clip at static/factory.mp4. The welcome
panel uses a navy/teal fallback when that file is absent. Keep the clip short.
Use only workshop footage cleared for publication.

## GitHub review
Put this source in a review branch of the intended repository. Keep hosting
secrets, production Excel uploads, and the private database outside Git.
The package bundles the original thesis demo dataset and artifacts. Confirm
rights for redistributing them before publishing to a public repository.
The simulator includes explicit app-specific ingestion changes. Regenerating
mai_sim.py with the old generator requires reapplying those changes.

## This verification run
Python compilation and three new workflow tests passed. These cover the
original workbook round-trip, all seven rule/priority schedules for J7, Excel
export, invalid routing, persistence, approval and cross-factory denial at
the storage layer. No new private hosting, browser test, or GitHub push was
performed. Dependency installation was blocked by a package registry timeout.
The CP-SAT checks, OIDC flow, browser/UI acceptance, real multi-user pilot and
first-time user test remain pending. No factory video is bundled.
