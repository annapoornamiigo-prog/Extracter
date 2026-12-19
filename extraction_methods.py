"""Explicit method selection; never modify or replace baseline engine."""
from engine import crawl as baseline_crawl
from engine_newer import crawl as newer_crawl

def extract(url, *, method='baseline', **kwargs):
    methods={'baseline':baseline_crawl,'newer':newer_crawl}
    if method not in methods:
        raise ValueError('Unknown extraction method')
    return methods[method](url, **kwargs)
