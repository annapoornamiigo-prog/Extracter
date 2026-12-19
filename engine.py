"""ExtractFlow public-web extraction engine. Respects robots.txt and same-origin scope."""
import re, json, ipaddress, socket, html as htmlmod, time, xml.etree.ElementTree as ET
from urllib.parse import urlsplit, urljoin, urldefrag, urlencode
from urllib.robotparser import RobotFileParser
from collections import deque
import httpx
from bs4 import BeautifulSoup
import phonenumbers
from intelligence import cards

UA='ExtractFlow/0.3 (+local business contact research)'
EMAIL=re.compile(r'[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}',re.I)
KEY=re.compile(r'contact|team|staff|people|about|management|leadership|director|branch|partner|distributor|directory|who-we-are|our-',re.I)
FIELDS=['type','name','designation','company','email','phone','linkedin','instagram','facebook','twitter','youtube','whatsapp','tiktok','pinterest','threads','other_social','website','source','status']
MAX_BYTES=4_000_000

def url_origin(url):
    p=urlsplit(url)
    try: port=p.port
    except ValueError as e: raise ValueError(f'Invalid URL authority or port: {e}')
    return (p.scheme,p.hostname,port)

def same_origin(url, origin):
    try:
        p=urlsplit(url)
        return p.scheme in ('http','https') and not p.username and not p.password and url_origin(url)==origin
    except ValueError:
        return False

def safe_url(url):
    p=urlsplit(url)
    if p.scheme not in ('http','https') or not p.hostname or p.username or p.password: raise ValueError('Enter a public HTTP(S) URL')
    try: port=p.port
    except ValueError as e: raise ValueError(f'Invalid URL authority or port: {e}')
    try: infos=socket.getaddrinfo(p.hostname,port or (443 if p.scheme=='https' else 80),type=socket.SOCK_STREAM)
    except socket.gaierror as e: raise ValueError(f'Cannot resolve host: {e}')
    if not infos: raise ValueError('Host did not resolve')
    for item in infos:
        ip=ipaddress.ip_address(item[4][0])
        if not ip.is_global: raise ValueError('Non-public network addresses are not allowed')
    return url

class WebsiteChallengeError(RuntimeError):
    pass

def check_challenge(response):
    if response.headers.get('cf-mitigated','').lower() == 'challenge':
        raise WebsiteChallengeError('BLOCKED_CHALLENGE: Cloudflare challenge; use authorized HTML import or request website permission')

def fetch(client,url):
    for _ in range(6):
        safe_url(url)
        with client.stream('GET',url,follow_redirects=False) as r:
            if r.is_redirect:
                loc=r.headers.get('location')
                if not loc: raise ValueError('Redirect missing destination')
                url=urljoin(url,loc); continue
            check_challenge(r)
            r.raise_for_status(); data=bytearray()
            for chunk in r.iter_bytes():
                data.extend(chunk)
                if len(data)>MAX_BYTES: raise ValueError('Page exceeds 4 MB size limit')
            ct=r.headers.get('content-type','').lower()
            if 'application/pdf' in ct or urlsplit(str(r.url)).path.lower().endswith('.pdf'):
                try:
                    import fitz
                    with fitz.open(stream=bytes(data),filetype='pdf') as doc:
                        text='\f'.join(page.get_text('text') for page in list(doc)[:50])
                    return str(r.url),text,'application/x-extractflow-pdf-text'
                except ImportError: return str(r.url),'','application/pdf'
            return str(r.url),bytes(data).decode(r.encoding or 'utf-8',errors='replace'),ct
    raise ValueError('Too many redirects')

def row(**kwargs): return {k:kwargs.get(k,'') for k in FIELDS}
def scalar(v): return v if isinstance(v,str) else ''
def phones(text,region):
    found=set()
    for m in phonenumbers.PhoneNumberMatcher(text,region):
        if phonenumbers.is_valid_number(m.number): found.add(phonenumbers.format_number(m.number,phonenumbers.PhoneNumberFormat.E164))
    return sorted(found)
def nodes(obj):
    if isinstance(obj,dict):
        yield obj
        for v in obj.values(): yield from nodes(v)
    elif isinstance(obj,list):
        for v in obj: yield from nodes(v)
def parse(html,url,region='IN'):
    """Extract page metadata, structured entities, tables, headings, links, media and contacts."""
    s=BeautifulSoup(html,'html.parser'); out=cards(html,url,row,phones,region)
    title=s.title.get_text(' ',strip=True) if s.title else ''
    desc=s.find('meta',attrs={'name':re.compile('description',re.I)})
    canonical=s.find('link',rel='canonical')
    out.append(row(type='page',name=title,designation='',website=scalar(canonical.get('href')) if canonical else url,
                   source=url,status='Page metadata; description='+ (desc.get('content','')[:1000] if desc else '')))
    # JSON-LD: retain recognized business entities and common structured content.
    entity_types={'Person':'person','Organization':'company','LocalBusiness':'company','Corporation':'company',
                  'ProfessionalService':'company','Product':'product','Article':'article','NewsArticle':'article',
                  'Event':'event','JobPosting':'job','Course':'course','Place':'place'}
    for script in s.select('script[type="application/ld+json"]'):
        try: data=json.loads(script.get_text())
        except (ValueError,TypeError): continue
        for n in nodes(data):
            types=n.get('@type',[]); types=[types] if isinstance(types,str) else types
            kind=next((entity_types[t] for t in types if t in entity_types),'')
            if not kind: continue
            name=scalar(n.get('name') or n.get('headline') or n.get('title'))
            if not name: continue
            works=n.get('worksFor',{}); company=scalar(works.get('name')) if isinstance(works,dict) else scalar(works)
            links=n.get('sameAs',[]); links=[links] if isinstance(links,str) else links
            out.append(row(type=kind,name=name,designation=scalar(n.get('jobTitle')),company=company,
                email=scalar(n.get('email')).removeprefix('mailto:'),phone=scalar(n.get('telephone')),
                linkedin=next((x for x in links if isinstance(x,str) and 'linkedin.com/' in x),''),
                website=scalar(n.get('url')) or scalar(n.get('image')),
                source=url,status='JSON-LD '+','.join(types)))
    # Tables are preserved row-by-row, including header labels.
    for ti,table in enumerate(s.select('table')[:100],1):
        trs=table.select('tr')[:1000]
        first=trs[0] if trs else None
        headers=[x.get_text(' ',strip=True)[:250] for x in first.find_all(['th','td'],recursive=False)] if first else []
        normalized=[re.sub(r'[^a-z0-9]+',' ',h.lower()).strip() for h in headers]
        def col(*terms):
            return next((i for i,h in enumerate(normalized) if any(term in h for term in terms)),None)
        name_i=col('name','employee','contact person','person','staff','member','scientist','director')
        role_i=col('designation','job title','position','role','title','department')
        email_i=col('email','e mail','mail id')
        phone_i=col('phone','telephone','mobile','contact number','tel')
        company_i=col('company','organization','organisation','laboratory','lab name','firm')
        for ri,tr in enumerate(trs,1):
            cells=[x.get_text(' ',strip=True)[:1000] for x in tr.find_all(['th','td'],recursive=False)]
            if not cells: continue
            out.append(row(type='table_row',name=' | '.join(headers)[:500],designation='',
                website=json.dumps({'table':ti,'row':ri,'headers':headers,'cells':cells},ensure_ascii=False),
                source=url,status='HTML table row'))
            if ri==1 and first and first.find('th'): continue
            def cell(idx):
                return cells[idx].strip() if idx is not None and idx<len(cells) else ''
            person_name=cell(name_i)
            if person_name and len(person_name.split())>=2 and not EMAIL.fullmatch(person_name) and not re.search(r'\d{4,}',person_name):
                person_email=cell(email_i)
                person_phone=cell(phone_i)
                out.append(row(type='person',name=person_name[:250],designation=cell(role_i)[:250],
                    company=cell(company_i)[:250],email=person_email if EMAIL.fullmatch(person_email) else '',
                    phone='; '.join(phones(person_phone,region)) if person_phone else '',source=url,
                    status='Person extracted from labelled HTML directory table; verify identity and contact ownership'))
            elif email_i is not None and EMAIL.fullmatch(cell(email_i)):
                out.append(row(type='email',email=cell(email_i),company=cell(company_i)[:250],source=url,
                    status='Email extracted from labelled HTML directory table; ownership not inferred'))
            if phone_i is not None and cell(phone_i):
                for table_phone in phones(cell(phone_i),region):
                    out.append(row(type='phone',phone=table_phone,company=cell(company_i)[:250],source=url,
                        status='Phone extracted from labelled HTML directory table; ownership not inferred'))
    # Headings, visible page text, and metadata.
    for h in s.select('h1,h2,h3,h4,h5,h6')[:250]:
        val=h.get_text(' ',strip=True)
        if val: out.append(row(type='heading',name=val[:500],source=url,status=h.name.upper()))
    for pi,p in enumerate(s.select('main p, article p, section p, body > p')[:1000],1):
        val=p.get_text(' ',strip=True)
        if len(val)>=40:
            out.append(row(type='text',name=val[:2000],source=url,status=f'Paragraph {pi}'))
    for li in s.select('main li, article li, body > ul li, body > ol li')[:1000]:
        val=li.get_text(' ',strip=True)
        if len(val)>=8:
            out.append(row(type='list_item',name=val[:1000],source=url,status='Visible list content'))
    for meta in s.select('meta[property],meta[name]')[:300]:
        key=meta.get('property') or meta.get('name'); value=meta.get('content','')
        if key and value: out.append(row(type='metadata',name=key[:250],designation=value[:1000],source=url,status='HTML metadata'))
    for tag in s.select('script,style,noscript'):
        tag.decompose()
    text=s.get_text(' ',strip=True)
    for email in sorted(set(EMAIL.findall(text)+[a['href'][7:].split('?')[0] for a in s.select('a[href^="mailto:"]') if EMAIL.fullmatch(a['href'][7:].split('?')[0])])):
        out.append(row(type='email',email=email,source=url,status='Published; ownership not inferred'))
    teltext=' '.join(a['href'][4:] for a in s.select('a[href^="tel:"]'))
    # Prefer explicit telephone links. Only use visible text when it is adjacent to a phone label,
    # reducing false positives from dates, IDs, prices and other numeric strings.
    page_phone_text=' '.join(re.findall(r'(?i)(?:phone|telephone|tel\.?|call|contact)\s*[:：-]?\s*([+()\d ./-]{7,25})', text))
    for phone in phones(teltext+' '+page_phone_text,region):
        out.append(row(type='phone',phone=phone,source=url,status='Published phone link or labelled number; ownership not inferred'))
    # Preserve internal and external hyperlinks as structured records; crawler separately filters same-origin links.
    links=[]
    for a in s.select('a[href]')[:2000]:
        link=urljoin(url,a['href']); p=urlsplit(link); label=a.get_text(' ',strip=True)[:500]
        if p.scheme not in ('http','https'): continue
        links.append(link)
        out.append(row(type='link',name=label,website=link,source=url,status='Hyperlink'))
        host=(p.hostname or '').lower()
        platforms={'linkedin':'linkedin.com','instagram':'instagram.com','facebook':'facebook.com','twitter':'twitter.com','youtube':'youtube.com','whatsapp':'whatsapp.com','tiktok':'tiktok.com','pinterest':'pinterest.com','threads':'threads.net'}
        platform=next((k for k,d in platforms.items() if host==d or host.endswith('.'+d)),None)
        if host in ('x.com','www.x.com'): platform='twitter'
        if host in ('wa.me','youtu.be'): platform='whatsapp' if host=='wa.me' else 'youtube'
        if platform and p.path not in ('','/'):
            out.append(row(type='social_link',name=label,website=link,source=url,status='Published social link; ownership unverified',**{platform:link}))
        if p.hostname and (p.hostname=='linkedin.com' or p.hostname.endswith('.linkedin.com')) and p.path.startswith(('/in/','/company/')):
            out.append(row(type='profile_link',linkedin=link.split('?')[0],source=url,status='LinkedIn URL; identity unverified'))
    for img in s.select('img[src]')[:500]:
        src=urljoin(url,img.get('src','')); alt=img.get('alt','').strip()
        out.append(row(type='image',name=alt[:500],website=src,source=url,status='Image URL'))
    return out,links

def parse_pdf_text(text,url,region='IN'):
    """Keep PDF pages and extractable tables as separate evidence-linked records."""
    out=[]
    try:
        import fitz
        # The original bytes are parsed in fetch(); text-only fallback is retained here.
    except ImportError:
        pass
    for i,page_text in enumerate(text.split('\f'),1):
        page_text=page_text.strip()
        if page_text:
            out.append(row(type='pdf_page_text',name=page_text[:12000],source=url,status=f'PDF page {i}; extracted text'))
            for email in sorted(set(EMAIL.findall(page_text))):
                out.append(row(type='email',email=email,source=url,status=f'Published in PDF page {i}; ownership not inferred'))
            for phone in phones(page_text,region):
                out.append(row(type='phone',phone=phone,source=url,status=f'Numbering-plan match in PDF page {i}; ownership not inferred'))
    return out

def dedup(rows):
    seen={}
    for r in rows:
        key=tuple((r.get(k,'') or '').strip().casefold() for k in FIELDS)
        seen[key]=r
    return list(seen.values())

def robots_for(client,base):
    rp=RobotFileParser(); ru=urljoin(base,'/robots.txt')
    try:
        _,body,ct=fetch(client,ru)
        if ct.startswith('text/html'): raise ValueError('robots.txt returned HTML')
        rp.parse(body.splitlines())
    except httpx.HTTPStatusError as e:
        if e.response.status_code==404: rp.parse([])
        else: raise RuntimeError('Robots policy unavailable: '+str(e))
    return rp

def sitemap_candidates(client,base,robots,origin,cap=300):
    """Discover same-origin page URLs from declared sitemap files; robots rules still apply."""
    found=[]
    seeds=list(robots.site_maps() or []) if hasattr(robots,'site_maps') else []
    if not seeds: seeds=[urljoin(base,'/sitemap.xml')]
    seen_maps=set()
    while seeds and len(seen_maps)<5 and len(found)<cap:
        sm=seeds.pop(0)
        try:
            ps=urlsplit(sm)
            if not same_origin(sm,origin) or not robots.can_fetch(UA,sm): continue
            if sm in seen_maps: continue
            seen_maps.add(sm)
            _,body,ct=fetch(client,sm)
            if 'xml' not in ct and not body.lstrip().startswith('<?xml') and '<urlset' not in body[:500] and '<sitemapindex' not in body[:500]: continue
            root=ET.fromstring(body)
            is_index=root.tag.split('}')[-1].lower()=='sitemapindex'
            for loc in root.iter():
                if loc.tag.split('}')[-1].lower()!='loc': continue
                target=(loc.text or '').strip()
                if not target: continue
                if not same_origin(target,origin): continue
                tp=urlsplit(target)
                if is_index:
                    if len(seen_maps)+len(seeds)<5: seeds.append(target)
                    continue
                if tp.path.lower().endswith(('.xml','.xml.gz')): continue
                if robots.can_fetch(UA,target): found.append(target)
                if len(found)>=cap: break
        except Exception:
            continue
    return sorted(dict.fromkeys(found), key=lambda x: (0 if KEY.search(urlsplit(x).path) or urlsplit(x).path.lower().endswith('.pdf') else 1, len(urlsplit(x).path)))

def crawl(url,limit=15,region='IN',progress=lambda x:None,delay=0.35,render='auto',resume_queue=None,resume_seen=None,checkpoint=None):
    safe_url(url); p=urlsplit(url); origin=url_origin(url); queue=deque(resume_queue if resume_queue is not None else [url]); seen=set(resume_seen or []); results=[]; errors=[]
    with httpx.Client(headers={'User-Agent':UA,'Accept':'text/html,application/pdf;q=0.9,*/*;q=0.5'},timeout=20,trust_env=False) as c:
        try: robots=robots_for(c,url)
        except Exception as e: return [],['Robots policy unavailable; crawl stopped: '+str(e)]
        if resume_queue is None:
            for sitemap_url in sitemap_candidates(c,url,robots,origin):
                if sitemap_url not in queue and len(queue)<500: queue.append(sitemap_url)
        while queue and len(seen)<max(1,min(int(limit),100)):
            u=queue.popleft()
            if u in seen or not same_origin(u,origin): continue
            seen.add(u); progress(f'Scanning {len(seen)}: {u}')
            if not robots.can_fetch(UA,u):
                errors.append('Robots disallowed: '+u)
                if checkpoint: checkpoint(list(queue), sorted(seen), dedup(results), list(errors))
                continue
            try:
                final,body,ct=fetch(c,u)
                if url_origin(final)!=origin: errors.append('Cross-origin redirect skipped: '+u); continue
                if ct=='application/x-extractflow-pdf-text':
                    results.extend(parse_pdf_text(body,final,region))
                    continue
                if 'html' not in ct:
                    if ct=='application/pdf': errors.append('PDF skipped (install PyMuPDF): '+u)
                    continue
                rows,links=parse(body,final,region)
                visible_text_len=len(BeautifulSoup(body,'html.parser').get_text(' ',strip=True))
                is_js_shell=bool(re.search(r"""__NEXT_DATA__|__NUXT__|ng-app|data-reactroot|id=["'](?:root|app)["']""", body, re.I))
                if render != 'http' and (render != 'auto' or visible_text_len < 1200 or is_js_shell):
                    try:
                        from adapters import fetch_rendered
                        rendered, adapter = fetch_rendered(final, render)
                        rows2, links2 = parse(rendered, final, region)
                        if len(rows2) > len(rows): rows, links = rows2, list(set(links+links2))
                        progress(f'Rendered with {adapter}: {final}')
                    except Exception as adapter_error: errors.append(f'Dynamic rendering unavailable for {final}: {adapter_error}')
                results.extend(rows)
                for link in sorted((x for x in links if same_origin(x,origin)), key=lambda x: (0 if re.search(r'contact|leadership|management|team|people|about|directory|staff|support|location|branch',urlsplit(x).path,re.I) else 1, len(x))):
                    lp=urlsplit(link)
                    if (KEY.search(lp.path) or lp.path.lower().endswith('.pdf')) and link not in seen and len(queue)<500:
                        if link in queue: queue.remove(link)
                        queue.appendleft(link)
            except WebsiteChallengeError as e:
                errors.append(f'{u}: {e}')
                break
            except Exception as e: errors.append(f'{u}: {e}')
            finally:
                if checkpoint: checkpoint(list(queue), sorted(seen), dedup(results), list(errors))
                time.sleep(max(0,min(delay,3)))
    return dedup(results),errors

def public_search_discovery(name, company, endpoint=None):
    """Discover public result URLs via an operator-configured SearXNG instance."""
    import os
    endpoint=(endpoint or os.getenv('SEARXNG_URL','')).strip().rstrip('/')
    if not endpoint or not name or not company: return [], ['SearXNG discovery not configured or missing name/company.']
    try:
        safe_url(endpoint)
        with httpx.Client(timeout=12,trust_env=False,headers={'User-Agent':UA}) as client:
            response=client.get(endpoint+'/search?'+urlencode({'q':f'"{name}" "{company}" contact email phone','format':'json'}))
            response.raise_for_status(); payload=response.json()
        results=[]
        for item in payload.get('results',[])[:10]:
            link=item.get('url','')
            try: safe_url(link)
            except Exception: continue
            results.append(row(type='public search result',name=name,company=company,website=link,source=link,status='Public search candidate; verify identity and source'))
        return results, []
    except Exception as exc: return [], [f'Public search discovery failed: {exc}']

def enrich_profile(profile,name,company,website,region='IN',limit=10,progress=lambda x:None):
    p=urlsplit(profile)
    if p.scheme!='https' or not p.hostname or not (p.hostname=='linkedin.com' or p.hostname.endswith('.linkedin.com')) or not p.path.startswith('/in/'):
        raise ValueError('Enter a valid LinkedIn profile URL')
    results=[row(type='person',name=name,company=company,linkedin=profile,website=website,status='User supplied; identity unverified')]; errors=[]
    discovered, search_errors = public_search_discovery(name,company); results.extend(discovered); errors.extend(search_errors)
    if website:
        records,errors=crawl(website,limit,region,progress)
        for r in records:
            if r['type']=='person' and name and r['name'].casefold().strip()==name.casefold().strip():
                r['linkedin']=profile; r['status']='Published name match; profile association requires review'; results.append(r)
            elif r['type'] in ('company','unassigned contact','profile link'): results.append(r)
    return dedup(results),errors
