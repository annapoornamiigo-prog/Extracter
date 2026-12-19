from search_discovery import recover_indexed

def test_indexed_recovery():
    def search(query,limit):
        return [{'href':'https://example.com/contact#main','body':'Email: info@example.com T: +97444688220'},{'href':'https://example.com.evil.org/','body':'bad@evil.org'}]
    rows,errors=recover_indexed('https://example.com','Example','QA',search)
    assert not errors
    assert any(r.get('email')=='info@example.com' for r in rows)
    assert any(r.get('phone')=='+97444688220' for r in rows)
    assert all(r['source']=='https://example.com/contact' for r in rows)
    assert all('not independently verified' in r['status'] for r in rows)

def test_provider_failure():
    def search(query,limit): raise RuntimeError('unavailable')
    rows,errors=recover_indexed('https://example.com',search=search)
    assert not rows and errors
