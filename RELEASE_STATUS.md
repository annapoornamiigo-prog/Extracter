# ExtractFlow release status

## Repository
This repository is public. The application is published as individual Python source modules and configuration files. A downloadable ZIP remains available in the ChatGPT conversation; GitHub does not yet contain a binary ZIP release asset.

## Verification
Local test run against the packaged v0.5 source: 11 passed, 1 skipped. The skipped browser test requires Chromium. GitHub Actions has been configured to run the automated suite on pushes and pull requests.

## Not yet verified
- No 50-company live benchmark has been completed.
- Optional Scrapling, Crawl4AI, and Playwright engines require installing their extras and browser binaries before live validation.
- No production deployment has been created. A persistent Python worker and durable database are required; a static/serverless frontend alone is insufficient.
- LinkedIn module uses user-provided profile details and public search sources; it does not access private LinkedIn member data.

## Safety and operations
Only access public pages where permitted. Respect robots.txt, site terms, rate limits, privacy obligations, and technical restrictions. Do not bypass login, CAPTCHAs, paywalls, or access controls. Never commit secrets or personal contact datasets.
