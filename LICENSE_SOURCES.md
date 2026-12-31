# Sources, license and delivery authorization

## Original material

The scenario, application code, tests, data generator, task wording, reference implementation and documentation in this package were created specifically for ClawHunt order #18236. No scenario, answer, customer data or source code was copied from order #17748 or any other previous delivery. No proprietary industrial repository was used. The application models an original local payment simulator rather than a real payment provider.

All 60,000 customer/order records are generated deterministically from numeric indices. The `.test` and `.invalid` domains, `202-555` telephone range and Example Avenue addresses are synthetic. The four `local-secret-*` values are intentionally public test constants and authorize no real service. No production database, access token, personal data or purchased asset is included.

## Third-party components

The application declares FastAPI, SQLAlchemy, Uvicorn, pytest, HTTPX and Greenlet dependencies, with transitive packages resolved and artifact hashes recorded in `environment/requirements.lock`. These components remain under their respective upstream licenses; no upstream source is vendored in the application. `licenses/report.json` is generated from installed distribution metadata and records the actually inspected versions. The Python base image is referenced by its public Docker Hub name and remains subject to its image licenses.

## Authorization

To the extent the author can grant rights, original material in this package is supplied under the MIT License in `LICENSE`. This includes permission to reproduce, modify and use it for AI model training and evaluation. This grant does not replace or expand third-party dependency licenses, and it does not imply that any real merchant, person or production system exists.
