import re
import phonenumbers

LABEL = re.compile(r'(?i)(?:^|[\s;|])(?P<label>telephone|tel|phone|mobile|mob|fax|whatsapp|email|e-mail|[TMFE])\s*:\s*')
EMAIL = re.compile(r'[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}')
NUMBER = re.compile(r'(?:\+|\(\+)?\d[\d ()\-]{5,}\d')
KINDS = {'t':'phone','tel':'phone','telephone':'phone','phone':'phone','m':'mobile','mob':'mobile','mobile':'mobile','f':'fax','fax':'fax','e':'email','email':'email','e-mail':'email','whatsapp':'whatsapp'}

def recover_contacts(records, region='IN'):
    result = []
    seen = set()
    for row in records:
        if row.get('type') not in ('text','list_item','pdf_page_text','table_row','heading'):
            continue
        text = row.get('name','') or ''
        matches = list(LABEL.finditer(text))
        for i, match in enumerate(matches):
            kind = KINDS[match.group('label').lower()]
            segment = text[match.end():matches[i+1].start() if i+1<len(matches) else len(text)]
            values = EMAIL.findall(segment) if kind=='email' else NUMBER.findall(segment)
            for value in values:
                if kind=='email':
                    value=value.lower()
                else:
                    try:
                        n=phonenumbers.parse(value,region)
                        if not phonenumbers.is_possible_number(n): continue
                        value=phonenumbers.format_number(n,phonenumbers.PhoneNumberFormat.E164)
                    except phonenumbers.NumberParseException:
                        continue
                key=(row.get('input_url',''),row.get('source',''),kind,value)
                if key in seen: continue
                seen.add(key)
                result.append({'type':kind,'company':row.get('company',''),'input_url':row.get('input_url',''),'source':row.get('source',''),kind:value,'status':'Recovered from labelled raw text; candidate'})
    return result


def merge_recovery(records, recovered, region='IN'):
    from urllib.parse import urlsplit
    def key(row, kind):
        value = str(row.get(kind) or '').strip()
        if not value: return None
        if kind == 'email': value = value.lower()
        else:
            try:
                n = phonenumbers.parse(value, region)
                value = phonenumbers.format_number(n, phonenumbers.PhoneNumberFormat.E164)
            except phonenumbers.NumberParseException:
                return None
        try:
            host = urlsplit(row.get('input_url') or row.get('source') or '').hostname or ''
        except ValueError:
            return None
        return (host.removeprefix('www.'), row.get('company','').strip().lower(), kind, value)
    kinds=('phone','fax','mobile','email','whatsapp')
    known={k for row in records for kind in kinds if (k:=key(row,kind))}
    grouped={}
    for row in recovered:
        k=key(row,row['type'])
        if not k or k in known: continue
        if k not in grouped:
            grouped[k]=dict(row, evidence_urls=row.get('source',''))
        else:
            old=grouped[k]
            old['evidence_urls']=' | '.join(dict.fromkeys(filter(None,old['evidence_urls'].split(' | ')+[row.get('source','')])))
    return list(grouped.values())
