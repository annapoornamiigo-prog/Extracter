"""Opt-in benchmark against a user-supplied CSV of public company URLs."""
import argparse,csv,json,time
from engine import crawl

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('input'); ap.add_argument('--pages',type=int,default=20); ap.add_argument('--region',default='IN')
    ap.add_argument('--render',default='auto'); ap.add_argument('--output',default='benchmark_results.csv'); ap.add_argument('--max-sites',type=int,default=50)
    a=ap.parse_args()
    with open(a.input,newline='',encoding='utf-8-sig') as f: sites=list(csv.DictReader(f))[:max(1,min(a.max_sites,50))]
    rows=[]
    for i,item in enumerate(sites,1):
        url=item.get('url','').strip(); start=time.time()
        try:
            contacts,errors=crawl(url,a.pages,a.region,render=a.render)
            people=[x for x in contacts if x.get('type')=='person']; emails=[x for x in contacts if x.get('email')]; phones=[x for x in contacts if x.get('phone')]
            expected=int(item['expected_persons']) if item.get('expected_persons','').strip() else ''
            rows.append({'url':url,'people_found':len(people),'emails_found':len(emails),'phones_found':len(phones),'all_records':len(contacts),'expected_persons':expected,'person_recall_estimate':(min(len(people),expected)/expected if expected else ''),'seconds':round(time.time()-start,2),'errors':json.dumps(errors,ensure_ascii=False)})
            print(f'[{i}/{len(sites)}] {url}: {len(contacts)} total, {len(people)} people, {len(emails)} emails, {len(phones)} phones; errors={json.dumps(errors[:2],ensure_ascii=False)}')
        except Exception as e: rows.append({'url':url,'errors':str(e),'seconds':round(time.time()-start,2)})
    if rows:
        with open(a.output,'w',newline='',encoding='utf-8-sig') as f:
            w=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for r in rows for k in r))); w.writeheader(); w.writerows(rows)
    print(f'Wrote {len(rows)} results to {a.output}. Recall requires supplied ground truth.')
        print('SUMMARY: '+json.dumps({'sites':len(rows),'people':sum(int(r.get('people_found',0) or 0) for r in rows),'emails':sum(int(r.get('emails_found',0) or 0) for r in rows),'phones':sum(int(r.get('phones_found',0) or 0) for r in rows),'sites_with_errors':sum(bool(r.get('errors')) and r.get('errors')!='[]' for r in rows)},ensure_ascii=False)
if __name__=='__main__': main()
