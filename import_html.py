"""Extract from an authorized locally saved HTML page without network requests."""
import argparse
from pathlib import Path
from engine import parse, dedup
from exporters import export_csv

def main():
    p=argparse.ArgumentParser()
    p.add_argument('html_file',type=Path)
    p.add_argument('--url',required=True)
    p.add_argument('--company',default='')
    p.add_argument('--region',default='IN')
    p.add_argument('--output',type=Path,default=Path('imported_records.csv'))
    a=p.parse_args()
    rows,_=parse(a.html_file.read_text(encoding='utf-8',errors='replace'),a.url,a.region)
    for r in rows:
        if not r.get('company'): r['company']=a.company
        r['status']='Imported HTML; '+r.get('status','')
    a.output.write_bytes(export_csv(dedup(rows)))

if __name__=='__main__': main()
