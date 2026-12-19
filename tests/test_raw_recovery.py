from raw_recovery import recover_contacts

def test_al_hamad():
    rows=[dict(type='text',name='T: (+974) 446-88-220 F: (+974) 446-88-485 E: info@alhamadtrading.com',source='https://ahtqatar.com/',company='Al Hamad')]
    result=recover_contacts(rows,'QA')
    assert {r['type']:r[r['type']] for r in result}=={'phone':'+97444688220','fax':'+97444688485','email':'info@alhamadtrading.com'}
    assert all(r['source']==rows[0]['source'] for r in result)
    assert len(rows)==1

def test_unlabelled_not_contact():
    assert recover_contacts([dict(type='text',name='Order 1234567890')])==[]
