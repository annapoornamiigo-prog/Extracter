# ExtractFlow

Standalone dual-module application for public company-website extraction and professional-profile contact enrichment.

## Run locally
Python 3.11 or 3.12 is recommended.
- macOS: `chmod +x start_mac.command && ./start_mac.command`
- Windows: run `start_windows.bat`
- Manual: `pip install -r requirements.txt && streamlit run app.py`

## Modules
**Web Extractor:** accepts one or more public website URLs, checks robots.txt, restricts crawling to the submitted origin, discovers relevant contact/team/about/management pages and extracts page metadata, JSON-LD entities (people, organizations, products, articles, jobs, events and places), headings, paragraphs, list items, HTML tables, hyperlinks, images, published email addresses, phone numbers and LinkedIn URLs. Every record retains its source page. Results can be filtered in the interface and exported as CSV, Excel or JSON; exports include all extracted records.

**LinkedIn Extractor:** accepts `LinkedIn URL | Full name | Company | Official website`. It enriches user-supplied profile details from public company websites and optional SearXNG public search results. It does not log into or scrape authenticated LinkedIn pages or access private member data.

## Engines
HTTPX and BeautifulSoup are the baseline. Optional adapters are provided for Playwright, Crawl4AI and Scrapling; install `requirements-optional.txt` and run `playwright install chromium` to enable browser rendering. Adapter availability depends on installed package versions and browser binaries.

## Persistence and resume
SQLite stores extraction jobs, records, pending URLs and visited URLs. Checkpoints occur after each page; an in-flight request completes before a checkpoint is written.

## Tests
Run `python -m pytest -q`. Unit tests use local fixtures and do not establish live-site extraction accuracy. GitHub Actions runs the same test suite on pushes and pull requests.

## Container
Build `docker build -t extractflow .`; run with persistent storage: `docker run --rm -p 8501:8501 -v extractflow-data:/data extractflow`.

## Important limitations
- Respect robots.txt, site terms, rate limits and applicable privacy laws. Do not bypass login, CAPTCHAs, paywalls or access controls.
- Email syntax/domain checks and phone numbering-plan checks do not prove mailbox delivery, reachability, person ownership or consent.
- Contact-to-person association is a candidate unless supported by the same profile/staff card.
- A 50-company benchmark requires a supplied company list, ground truth and network-enabled runner. It has not been completed.
- Production exposure requires authentication, tenant isolation, durable background workers, database backups, monitoring, abuse controls and privacy review.
- PyMuPDF is AGPL-3.0/commercial dual-licensed; review licensing before proprietary distribution.
- LinkedIn enrichment is based on user-provided profile details and public search results, not authenticated LinkedIn scraping.

## Render deployment (persistent storage)
A Render Blueprint is included in `render.yaml`. It provisions a persistent-disk web service (Starter plan, 1 GB disk), which is a paid configuration. Do not deploy until you have reviewed current Render pricing. During Blueprint setup, supply a strong `EXTRACTFLOW_PASSWORD`; the app refuses production startup without it. Optional public search enrichment uses `SEARXNG_URL`. The included password gate is suitable only for a small internal pilot; use SSO/OIDC and per-user authorization before broader production use.
