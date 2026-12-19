from urllib.parse import urlsplit, urldefrag

TOPICS=('contact email phone','about management team','products services','locations offices')

def discover_pages(website, search, max_results=5):
    """Search is an injected permitted provider; results are unverified candidates."""
    host=urlsplit(website).hostname
    if not host: raise ValueError('Website hostname required')
    host=host.lower().removeprefix('www.')
    found={}
    for topic in TOPICS:
        query=f'site:{host} {topic}'
        for hit in search(query,max_results):
            url=urldefrag(hit.get('href') or hit.get('url') or '')[0]
            try:
                p=urlsplit(url)
                if p.scheme not in ('https','http') or p.username or p.password or not p.hostname: continue
                if p.hostname.lower().removeprefix('www.') != host: continue
                _=p.port
            except ValueError:
                continue
            if url not in found:
                found[url]={'url':url,'title':hit.get('title',''),'snippet':hit.get('body') or hit.get('snippet',''),'query':query,'status':'Indexed candidate; not independently verified'}
    return list(found.values())
