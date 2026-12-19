"""Evidence-aware contact validation. Validation never claims ownership or consent."""
import re, socket
import phonenumbers

EMAIL_RE = re.compile(r"^[A-Z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Z0-9](?:[A-Z0-9-]{0,61}[A-Z0-9])?(?:\.[A-Z0-9](?:[A-Z0-9-]{0,61}[A-Z0-9])?)+$", re.I)

def verify_email(value: str, check_dns: bool = True) -> dict:
    value = (value or '').strip()
    if not EMAIL_RE.fullmatch(value) or len(value) > 254:
        return {'value': value, 'status': 'invalid_format', 'domain_resolves': False,
                'meaning': 'Invalid email syntax; not a deliverability test.'}
    domain = value.rsplit('@', 1)[1].lower()
    if not check_dns:
        return {'value': value, 'status': 'syntax_valid', 'domain_resolves': None,
                'meaning': 'Syntax only; ownership and deliverability unverified.'}
    try:
        socket.getaddrinfo(domain, 443, type=socket.SOCK_STREAM)
        return {'value': value, 'status': 'domain_resolves', 'domain_resolves': True,
                'meaning': 'Domain resolves; mailbox existence, ownership and deliverability unverified.'}
    except (OSError, UnicodeError):
        return {'value': value, 'status': 'domain_not_resolved', 'domain_resolves': False,
                'meaning': 'Domain did not resolve during this check; retry before discarding.'}

def verify_phone(value: str, region: str = 'IN') -> dict:
    value = (value or '').strip()
    try:
        parsed = phonenumbers.parse(value, region)
        valid = phonenumbers.is_valid_number(parsed)
        return {'value': value, 'normalized': phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164) if valid else '',
                'status': 'valid_format' if valid else 'invalid_format',
                'meaning': 'Numbering-plan validation only; does not prove reachability, ownership or consent.'}
    except phonenumbers.NumberParseException:
        return {'value': value, 'normalized': '', 'status': 'invalid_format',
                'meaning': 'Could not parse using supplied region.'}

def verify_record(record: dict, region: str = 'IN', check_dns: bool = True) -> dict:
    result = dict(record)
    if result.get('email'): result['email_verification'] = verify_email(result['email'], check_dns)
    if result.get('phone'): result['phone_verification'] = verify_phone(result['phone'], region)
    result['verification_notice'] = 'Format/domain checks do not prove identity, ownership, deliverability or consent.'
    return result
