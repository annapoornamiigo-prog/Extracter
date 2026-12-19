"""Optional extraction adapters. Each adapter fails closed to the HTTPX baseline."""
from __future__ import annotations

class AdapterUnavailable(RuntimeError):
    pass

def fetch_with_playwright(url: str, timeout_ms: int = 25000) -> str:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise AdapterUnavailable('Install Playwright and run: playwright install chromium') from exc
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        try:
            page = browser.new_page()
            page.goto(url, wait_until='domcontentloaded', timeout=timeout_ms)
            page.wait_for_timeout(700)
            return page.content()
        finally:
            browser.close()

def fetch_with_crawl4ai(url: str) -> str:
    try:
        import asyncio
        from crawl4ai import AsyncWebCrawler
    except ImportError as exc:
        raise AdapterUnavailable('Install crawl4ai to enable Crawl4AI rendering') from exc
    async def run():
        async with AsyncWebCrawler(verbose=False) as crawler:
            result = await crawler.arun(url=url)
            if not getattr(result, 'success', True):
                raise RuntimeError(getattr(result, 'error_message', 'Crawl4AI request failed'))
            raw = getattr(result, 'html', '') or ''
            if not raw:
                raise RuntimeError('Crawl4AI returned no HTML')
            return raw
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(run())
    import threading
    box, err = [], []
    def target():
        try: box.append(asyncio.run(run()))
        except Exception as e: err.append(e)
    t=threading.Thread(target=target); t.start(); t.join()
    if err: raise err[0]
    return box[0]

def fetch_with_scrapling(url: str) -> str:
    try:
        from scrapling.fetchers import Fetcher
    except ImportError as exc:
        raise AdapterUnavailable('Install Scrapling to enable adaptive fetching') from exc
    response = Fetcher.get(url)
    if getattr(response, 'status', 200) >= 400:
        raise RuntimeError(f'Scrapling HTTP status {response.status}')
    return str(getattr(response, 'html', '') or response)

def fetch_rendered(url: str, engine: str = 'auto') -> tuple[str, str]:
    choices = {'playwright': [fetch_with_playwright], 'crawl4ai': [fetch_with_crawl4ai],
               'scrapling': [fetch_with_scrapling], 'auto': [fetch_with_playwright, fetch_with_crawl4ai]}
    errors=[]
    for fn in choices.get(engine, []):
        try: return fn(url), fn.__name__.replace('fetch_with_', '')
        except Exception as exc: errors.append(str(exc))
    raise AdapterUnavailable('; '.join(errors) or f'Unknown adapter: {engine}')
