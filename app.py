import pandas as pd
import streamlit as st
import storage
from engine import crawl,enrich_profile,FIELDS,parse,dedup
from verification import verify_record
from exporters import export_csv, export_json, export_xlsx

st.set_page_config(page_title='ExtractFlow',page_icon='🧭',layout='wide')
from auth import require_login
require_login()
st.title('🧭 ExtractFlow')
st.caption('Two independent modules: Web Extractor and Employee Identifier')
mode=st.sidebar.radio('Module',['Web Extractor','Employee Identifier'])
region=st.sidebar.text_input('Phone country (ISO)','IN').upper().strip() or 'IN'
limit=st.sidebar.slider('Maximum pages per website',1,100,25)
render=st.sidebar.selectbox('Rendering engine',['auto','http','playwright','crawl4ai','scrapling'],help='Optional engines require their packages; HTTPX is the baseline.')
st.sidebar.divider(); st.sidebar.subheader('Saved extraction jobs')
jobs=storage.history()
if jobs:
    selected=st.sidebar.selectbox('Select job',jobs,format_func=lambda j:f"#{j[0]} · {j[2]} · {j[3]} · {j[1][:16]}")
    if st.sidebar.button('Load job'):
        rec,err,q,v,settings,status,saved_mode=storage.load(selected[0])
        st.session_state['records']=rec; st.session_state['errors']=err; st.session_state['active_job']=selected[0]
        st.session_state['resume_state']={'queue':q,'visited':v,'settings':settings,'status':status,'mode':saved_mode}

if mode=='Web Extractor':
    st.subheader('Web Extractor — website-level data extraction')
    st.write('Enter a public website URL. ExtractFlow crawls the submitted site and relevant same-domain pages, then structures page metadata, JSON-LD entities, headings, tables, links, images, published emails and phone numbers. Export all results as CSV, Excel or JSON.')
    urls=st.text_area('Website URLs (one per line)',height=120,placeholder='https://example.com')
    with st.expander('Import authorized saved HTML (offline extraction)'):
        st.caption('Use a page you are authorized to save. No website requests are made during import.')
        html_file=st.file_uploader('Saved HTML page',type=['html','htm'])
        source_url=st.text_input('Original page URL',key='html_source_url')
        source_company=st.text_input('Company name',key='html_company')
        if st.button('Extract saved HTML',disabled=html_file is None):
            from urllib.parse import urlsplit
            if urlsplit(source_url).scheme not in ('http','https') or not urlsplit(source_url).hostname:
                st.error('Enter the original public HTTP(S) page URL.')
            elif html_file.size>10_000_000:
                st.error('HTML file exceeds 10 MB.')
            else:
                try:
                    imported,_=parse(html_file.getvalue().decode('utf-8',errors='replace'),source_url,region)
                    for record in imported:
                        if not record.get('company'): record['company']=source_company
                        record['status']='Imported HTML; '+record.get('status','')
                    st.session_state['records']=dedup(imported)
                    st.session_state['errors']=[]
                    st.session_state.pop('active_job',None)
                    st.session_state.pop('resume_state',None)
                    st.session_state['offline_import']=True
                    st.success(f'Imported {len(st.session_state["records"])} records.')
                except Exception as exc:
                    st.error(f'HTML import failed: {exc}')
else:
    st.subheader('Employee Identifier — profile-assisted enrichment')
    st.info('Uses profile URLs supplied by you and checks the official company website for published business contacts. It does not scrape logged-in LinkedIn pages or access private member data.')
    entries=st.text_area('One profile per line: LinkedIn URL | Full name | Company | Official website',height=150,placeholder='https://www.linkedin.com/in/example | Jane Doe | Example Ltd | https://example.com')

records_key='records'; errors_key='errors'
if st.button('Start / Resume extraction',type='primary',use_container_width=True):
    st.session_state['offline_import']=False
    all_records=st.session_state.get(records_key,[]); all_errors=st.session_state.get(errors_key,[])
    active=st.session_state.get('active_job'); active_ref=[active]; resume=st.session_state.get('resume_state',{})
    if mode=='Web Extractor':
        inputs=[x.strip() for x in urls.splitlines() if x.strip()]
        if not inputs: st.error('Enter at least one website URL.'); st.stop()
        for i,u in enumerate(inputs):
            status=st.empty(); bar=st.progress(0)
            def checkpoint(q,v,r,e):
                active_ref[0]=storage.save(mode,all_records+r,all_errors+e,'paused',q,v,{'url':u,'limit':limit,'region':region,'render':render},active_ref[0])
                st.session_state['active_job']=active_ref[0]
            try:
                q=resume.get('queue') if resume.get('settings',{}).get('url')==u else None
                v=resume.get('visited') if q is not None else None
                r,e=crawl(u,limit,region,lambda msg:status.write(msg),render=render,resume_queue=q,resume_seen=v,checkpoint=checkpoint)
                all_records.extend(r); all_errors.extend(e)
            except Exception as exc: all_errors.append(f'{u}: {exc}')
            bar.progress((i+1)/len(inputs))
            active=active_ref[0]
            active=storage.save(mode,all_records,all_errors,'completed',[],[],{'limit':limit,'region':region,'render':render},active)
            resume={}
    else:
        lines=[x.strip() for x in entries.splitlines() if x.strip()]
        if not lines: st.error('Enter profile details.'); st.stop()
        for i,line in enumerate(lines):
            parts=[p.strip() for p in line.split('|')]
            if len(parts)<4: all_errors.append(f'Line {i+1}: URL | Full name | Company | Official website'); continue
            try:
                r,e=enrich_profile(*parts[:4],region=region,limit=limit,progress=lambda msg:st.write(msg))
                all_records.extend(r); all_errors.extend(e)
            except Exception as exc: all_errors.append(f'Line {i+1}: {exc}')
        active=storage.save(mode,all_records,all_errors,'completed',[],[],{'limit':limit,'region':region,'render':render},active)
    st.session_state[records_key]=all_records; st.session_state[errors_key]=all_errors; st.session_state['active_job']=active
    st.success(f'Job #{active} saved. {len(all_records)} evidence records collected.')

if records_key in st.session_state:
    verified_records=[verify_record(r, region=region, check_dns=not st.session_state.get('offline_import',False)) for r in st.session_state[records_key]]
    df=pd.DataFrame(verified_records)
    st.subheader('Results')
    a,b,c,d=st.columns(4); a.metric('Total extracted records',len(df)); b.metric('People',int((df.type=='person').sum()) if len(df) else 0); c.metric('Companies',int((df.type=='company').sum()) if len(df) else 0); d.metric('Tables / links',int(df.type.isin(['table_row','link']).sum()) if len(df) else 0)
    if len(df) and 'type' in df:
        types=sorted(df.type.dropna().unique().tolist())
        selected_types=st.multiselect('Filter extracted data types',types,default=types)
        shown=df[df.type.isin(selected_types)]
    else:
        shown=df
    st.dataframe(shown,use_container_width=True,hide_index=True)
    st.caption('Exports below include all extracted records, regardless of the display filter.')
    export_records=verified_records
    st.download_button('Download CSV',export_csv(export_records),'ExtractFlow_web_extraction.csv','text/csv')
    st.download_button('Download JSON',export_json(export_records),'ExtractFlow_web_extraction.json','application/json')
    st.download_button('Download Excel',export_xlsx(export_records),'ExtractFlow_web_extraction.xlsx','application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    if any('BLOCKED_CHALLENGE' in e for e in st.session_state.get(errors_key,[])):
        st.warning('Website access challenge detected. Use an authorized saved HTML file or obtain website permission.')
    with st.expander('Errors and source limitations'): st.write(st.session_state.get(errors_key,[]))
    st.caption('Pause/resume is checkpoint-based: completed pages and pending URLs are saved so a stopped job can be resumed. A currently executing HTTP request completes before its checkpoint.')
