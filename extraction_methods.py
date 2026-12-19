"""Explicit method selection; never modify or replace baseline engine."""
from engine import crawl as baseline_crawl
from engine_newer import crawl as newer_crawl

def extract(url, *, method='baseline', **kwargs):
    methods={'baseline':baseline_crawl,'newer':newer_crawl}
    if method not in methods:
        raise ValueError('Unknown extraction method')
    return methods[method](url, **kwargs)


def extract_with_fallback(url, *, allow_browser=False, **kwargs):
    """Keep baseline results; retry only an empty, non-policy-blocked result."""
    options=dict(kwargs)
    options['render']='http'
    rows, errors=extract(url,method='baseline',**options)
    attempts=[{'method':'baseline','records':len(rows),'errors':list(errors)}]
    if rows or not allow_browser:
        return rows, attempts
    blocked=('robots','403','406','429','challenge','captcha','401','forbidden','denied','blocked','policy','redirect')
    if any(any(term in str(e).lower() for term in blocked) for e in errors):
        return rows, attempts
    # Only use browser rendering after an empty successful HTTP extraction.
    if errors:
        return rows, attempts
    options['render']='browser'
    extra, extra_errors=extract(url,method='baseline',**options)
    attempts.append({'method':'baseline-browser','records':len(extra),'errors':list(extra_errors)})
    return rows+extra, attempts
