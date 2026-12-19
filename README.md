# ExtractFlow

Standalone dual-module extraction application for company websites and public professional-profile discovery.

## Current package

The tested application package is `ExtractFlow_v0.5.zip`. It contains the Streamlit UI, website crawling adapters, public-source employee discovery, contact verification, SQLite job storage, checkpoint/resume support, benchmark runner, Dockerfile, and tests.

## Local validation

Latest local test run: **11 passed, 1 skipped**. The skipped test requires a locally installed Chromium browser. This is not a 50-company live benchmark and is not a production deployment.

## Run locally

1. Extract the ZIP.
2. Install dependencies from `requirements.txt`.
3. Run `streamlit run app.py`.

See the package README for platform-specific startup instructions and optional browser engines.

## Responsible use

Use only public, lawfully accessible business and professional information. Respect site terms, robots directives, rate limits, privacy laws, and applicable platform restrictions. Do not bypass login, access controls, CAPTCHAs, or technical restrictions. LinkedIn discovery is limited to public search-indexed sources; this package does not scrape authenticated LinkedIn pages.