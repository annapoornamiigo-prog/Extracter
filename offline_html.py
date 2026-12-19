"""Independent offline extraction; no network access."""
from urllib.parse import urlsplit
from bs4 import BeautifulSoup
from engine import parse, dedup

def extract_html(data, url, company='', region='IN'):
    if len(data)>10*1024*1024:
        raise ValueError('HTML exceeds 10 MiB limit')
    p=urlsplit(url)
    if p.scheme not in ('http','https') or not p.hostname or p.username or p.password:
        raise ValueError('A valid HTTP(S) source URL is required')
    _=p.port
    html=data.decode('utf-8',errors='replace') if isinstance(data,bytes) else data
    soup=BeautifulSoup(html,'html.parser')
    title=soup.title.get_text(strip=True).lower() if soup.title else ''
    if title in ('just a moment...','attention required! | cloudflare') or soup.select_one('#challenge-form'):
        raise ValueError('Saved page appears to be an access challenge, not website content')
    rows,_=parse(html,url,region)
    for row in rows:
        row['company']=row.get('company') or company
        row['status']='Imported HTML; '+row.get('status','')
    return dedup(rows)
