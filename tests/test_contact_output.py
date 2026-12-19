from contact_output import clean_contacts, consolidate

def test_clean_and_consolidate():
    rows=[{'company':'Example','source':'https://example.org/contact','email':'INFO@example.org','phone':'+1 415 555 2671','twitter':'https://x.com/login'},{'company':'Example','source':'https://example.org/about','email':'info@example.org','phone':'+14155552671','linkedin':'https://linkedin.com/company/example'}]
    original=[r.copy() for r in rows]
    clean=clean_contacts(rows,'US')
    assert len(clean)==3
    assert len([r for r in clean if r['email']])==1
    assert not any(r['twitter'] for r in clean)
    summary=consolidate(rows,'US')
    assert len(summary)==1 and summary[0]['email']=='info@example.org'
    assert summary[0]['phone']=='+14155552671'
    assert rows==original
