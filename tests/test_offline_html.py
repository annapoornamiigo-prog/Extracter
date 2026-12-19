import pytest
from offline_html import extract_html

def test_contacts():
    rows=extract_html(b'<a href="mailto:info@example.org">Email</a><a href="https://wa.me/96891285602">WhatsApp</a>','https://example.org/','Example','OM')
    assert any(r['email']=='info@example.org' for r in rows)
    assert any(r['whatsapp'] for r in rows)
    assert all(r['company']=='Example' for r in rows)

def test_challenge():
    with pytest.raises(ValueError,match='challenge'):
        extract_html(b'<title>Just a moment...</title>','https://example.org/')

def test_invalid_source():
    with pytest.raises(ValueError):
        extract_html(b'<p>Example</p>','file:///etc/passwd')
