import re
from urllib.parse import urljoin,urlsplit
from bs4 import BeautifulSoup
ROLE=re.compile(r'\b(?:chief|director|manager|engineer|officer|president|founder|owner|head|specialist|consultant|technician|partner|coordinator|lead|executive|scientist|analyst)\b',re.I)
NAME=re.compile(r"^[^\W\d_][\w.'’-]*(?:\s+[^\W\d_][\w.'’-]*){1,5}$",re.UNICODE)
EMAIL=re.compile(r'[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}')
def cards(html,url,make_row,phones,region):
    soup=BeautifulSoup(html,'html.parser'); out=[]
    for c in soup.select('article, li, [class*=team-member], [class*=staff-member], [class*=person], [class*=profile-card], [class*=employee]'):
        h=c.select_one('h2,h3,h4,h5,[class*=name]')
        if not h: continue
        name=h.get_text(' ',strip=True)
        if not NAME.fullmatch(name) or ROLE.search(name): continue
        lines=[x.strip() for x in c.stripped_strings if x.strip()!=name]
        role=next((x for x in lines if len(x)<100 and ROLE.search(x)), '')
        if not role or len(c.get_text(' ',strip=True))>1500: continue
        single=len(c.select('h2,h3,h4,h5'))<=1
        emails=set(EMAIL.findall(c.get_text(' ',strip=True))) if single else set()
        nums=phones(c.get_text(' ',strip=True),region) if single else []
        links=[urljoin(url,a['href']) for a in c.select('a[href]')] if single else []
        li=[x for x in links if urlsplit(x).hostname in ('linkedin.com','www.linkedin.com') and urlsplit(x).path.startswith('/in/')]
        out.append(make_row(type='person',name=name,designation=role,email=next(iter(emails)) if len(emails)==1 else '',phone=nums[0] if len(nums)==1 else '',linkedin=li[0] if len(li)==1 else '',source=url,status='Candidate from staff card; review association'))
    return out
