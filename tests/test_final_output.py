import csv,io
from final_output import export_final

def test_typed_fields():
    source='https://example.org/about'
    rows=[dict(type='person',name='Jane Doe',designation='QA Manager',source=source),dict(type='metadata',name='description',designation='Company profile',source=source),dict(type='image',name='Logo',website='https://example.org/logo.png',source=source),dict(type='link',name='Contact',website='https://example.org/contact',source=source)]
    result=list(csv.DictReader(io.StringIO(export_final(rows).decode('utf-8-sig'))))
    assert result[0]['Full Name']=='Jane Doe' and result[0]['Designation']=='QA Manager'
    assert result[1]['Designation']=='' and result[1]['Metadata Value']=='Company profile'
    assert result[2]['Image URL'].endswith('logo.png') and result[2]['Website']=='https://example.org/'
    assert result[3]['Link Text']=='Contact' and result[3]['Link URL'].endswith('/contact')
    assert all(r['Source URL']==source for r in result)
