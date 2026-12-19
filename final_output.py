import csv, io
from urllib.parse import urlsplit
SOCIAL=('linkedin','instagram','facebook','twitter','youtube','whatsapp','tiktok','pinterest','threads','other_social')
FIELDS=('Record Type','Company Name','Website','Full Name','Designation','Email','Phone','Mobile','Fax',*SOCIAL,'Page Title','Heading','Text Content','Metadata Key','Metadata Value','Link URL','Link Text','Page URL','Image URL','Image Alt Text','Product Name','Product URL','Table Data','Entity Name','Other Content','Source URL','Evidence URLs','Status')
def valid_url(s):
    try:
        p=urlsplit(s); return p.scheme in ('http','https') and bool(p.hostname)
    except ValueError: return False

def format_records(records):
    for r in records:
        t=r.get('type',''); n=r.get('name',''); d=r.get('designation',''); w=r.get('website',''); src=r.get('source',''); site=r.get('input_url','')
        if not valid_url(site) and valid_url(src):
            p=urlsplit(src); site=p.scheme+'://'+p.netloc+'/'
        out=dict.fromkeys(FIELDS,''); out.update({'Record Type':t,'Company Name':r.get('company',''),'Website':site if valid_url(site) else '', 'Email':r.get('email',''),'Phone':r.get('phone',''),'Mobile':r.get('mobile',''),'Fax':r.get('fax',''),'Source URL':src,'Evidence URLs':r.get('evidence_urls') or src,'Status':r.get('status','')})
        for f in SOCIAL: out[f]=r.get(f,'')
        if t=='person': out.update({'Full Name':n,'Designation':d})
        elif t=='page': out.update({'Page Title':n,'Page URL':w if valid_url(w) else src})
        elif t=='heading': out['Heading']=n
        elif t in ('text','list_item','pdf_page_text'): out['Text Content']=n
        elif t=='metadata': out.update({'Metadata Key':n,'Metadata Value':d})
        elif t in ('link','social_link','profile_link'): out.update({'Link URL':w if valid_url(w) else r.get('linkedin',''),'Link Text':n})
        elif t=='image': out.update({'Image URL':w if valid_url(w) else '', 'Image Alt Text':n})
        elif t=='product': out.update({'Product Name':n,'Product URL':w if valid_url(w) else ''})
        elif t=='table_row': out['Table Data']=w or n
        elif t=='company': out['Entity Name']=n
        else: out['Other Content']=' | '.join(filter(None,[n,d,w]))
        # Retain any source values not already represented in dedicated columns.
        remaining=[v for v in (n,d,w) if v and v not in out.values()]
        if remaining: out['Other Content']=' | '.join(dict.fromkeys(filter(None,[out['Other Content'],*remaining])))
        yield out

def export_final(records):
    b=io.StringIO(newline=''); writer=csv.DictWriter(b,fieldnames=FIELDS); writer.writeheader(); writer.writerows(format_records(records)); return b.getvalue().encode('utf-8-sig')
