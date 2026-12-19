from urllib.parse import urlsplit, urldefrag

TOPICS=('contact email phone','about management team','products services','locations offices')

def discover_pages(website, search, max_results=5):
    """Search is an injected permitted provider; results are unverified candidates."""
    host=urlsplit(website).hostname
    if not host: raise ValueError('Website hostname required')
    host=host.lower().removeprefix('www.')
    found={}
    failures=[]
    for query in [f'site:{host} {topic}' for topic in TOPICS]+[f'{host} contact',host]:
        try:
            hits=list(search(query,max_results))
        except Exception as exc:
            failures.append(str(exc))
            continue
        for hit in hits:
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
    if not found and failures:
        raise RuntimeError('; '.join(dict.fromkeys(failures)))
    return list(found.values())


def ddgs_search(query, limit):
    from ddgs import DDGS
    with DDGS() as client:
        return list(client.text(query,max_results=limit))

def recover_indexed(website, company='', region='IN', search=None):
    import re
    import phonenumbers
    from raw_recovery import recover_contacts
    provider=search or ddgs_search
    rows=[]
    errors=[]
    try:
        pages=discover_pages(website,provider)
    except Exception as exc:
        return [], ['Search provider unavailable: '+str(exc)]
    for page in pages:
        base={'company':company,'input_url':website,'source':page['url'],'status':'Indexed candidate; not independently verified'}
        rows.append(dict(base,type='link',name=page['title'],website=page['url']))
        snippet=page['snippet']
        if not snippet: continue
        rows.append(dict(base,type='text',name=snippet))
        for email in set(re.findall(r'[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}',snippet)):
            rows.append(dict(base,type='email',email=email.lower()))
        for row in recover_contacts([dict(base,type='text',name=snippet)],region):
            row['status']=base['status']
            rows.append(row)
    return rows,errors
