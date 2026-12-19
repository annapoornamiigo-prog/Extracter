"""Non-destructive contact candidate cleaning and company consolidation."""
import re
from urllib.parse import urlsplit
import phonenumbers
FIELDS=('email','phone','linkedin','instagram','facebook','twitter','youtube','whatsapp','tiktok','pinterest','threads','other_social')

def clean_contacts(records, region='IN'):
    found={}
    for r in records:
        site=r.get('input_url') or r.get('source') or ''
        host=(urlsplit(site).hostname or '').lower().removeprefix('www.')
        company=r.get('company') or ''
        for field in FIELDS:
            value=str(r.get(field) or '').strip()
            if not value: continue
            if field=='email':
                value=value.lower()
                if not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+',value): continue
            elif field=='phone':
                try:
                    n=phonenumbers.parse(value,region)
                    if not phonenumbers.is_possible_number(n): continue
                    value=phonenumbers.format_number(n,phonenumbers.PhoneNumberFormat.E164)
                except phonenumbers.NumberParseException: continue
            else:
                try: p=urlsplit(value)
                except ValueError: continue
                if p.scheme not in ('http','https') or not p.hostname: continue
                if any(x in p.path.lower().split('/') for x in ('login','share','sharer','intent','signup')): continue
            key=(host,field,value)
            if key not in found:
                found[key]={'company':company,'website_domain':host,'contact_type':field,'value':value,**{f:value if f==field else '' for f in FIELDS},'source':r.get('source',''),'status':'Candidate; ownership unverified'}
            elif r.get('source') and r['source'] not in found[key]['source'].split(' | '):
                found[key]['source']+=' | '+r['source']
    return list(found.values())

def consolidate(records, region='IN'):
    groups={}
    for r in records:
        site=r.get('input_url') or r.get('source') or ''
        host=(urlsplit(site).hostname or '').lower().removeprefix('www.')
        if not host: continue
        g=groups.setdefault(host,{'company':'','website_domain':host,**{f:'' for f in FIELDS},'source':'','status':'Candidate contacts; ownership unverified'})
        if not g['company']: g['company']=r.get('company') or ''
    for r in clean_contacts(records,region):
        g=groups.get(r['website_domain'])
        if g is None: continue
        f=r['contact_type']
        g[f]=' | '.join(filter(None,[g[f],r['value']]))
        g['source']=' | '.join(dict.fromkeys(filter(None,(g['source']+' | '+r['source']).split(' | '))))
    return list(groups.values())
