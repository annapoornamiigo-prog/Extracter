import pandas as pd
import streamlit as st
import storage
from engine import crawl,enrich_profile,FIELDS
from verification import verify_record
from exporters import export_csv, export_json, export_xlsx
from contact_output import clean_contacts, consolidate
from offline_html import extract_html
from final_output import export_final
from raw_recovery import recover_contacts, merge_recovery
from extraction_methods import extract_with_fallback
from search_discovery import recover_indexed

st.set_page_config(page_title='ExtractFlow',page_icon='🧭',layout='wide')
from auth import require_login
require_login()
st.title('🧭 ExtractFlow')
st.caption('Two independent modules: Web Extractor and Employee Identifier')
mode=st.sidebar.radio('Module',['Web Extractor','Employee Identifier'])
region=st.sidebar.text_input('Phone country (ISO)','IN').upper().strip() or 'IN'
limit=st.sidebar.slider('Maximum pages per website',1,100,25)
render=st.sidebar.selectbox('Rendering engine',['auto','http','playwright','crawl4ai','scrapling'],help='Optional engines require their packages; HTTPX is the baseline.')
search_recovery=st.sidebar.checkbox('Search-based contact recovery',value=False,help='Use indexed public snippets when direct extraction finds no email or phone; candidates are unverified.')
fallback=st.sidebar.checkbox('Optional browser fallback',value=False,help='Only after an empty, error-free HTTP result; never retries access blocks.')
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
else:
    st.subheader('Employee Identifier — profile-assisted enrichment')
    st.info('Uses profile URLs supplied by you and checks the official company website for published business contacts. It does not scrape logged-in LinkedIn pages or access private member data.')
    entries=st.text_area('One profile per line: LinkedIn URL | Full name | Company | Official website',height=150,placeholder='https://www.linkedin.com/in/example | Jane Doe | Example Ltd | https://example.com')

records_key='records'; errors_key='errors'
if st.button('Start / Resume extraction',type='primary',use_container_width=True):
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
                if fallback and q is None:
                    r,attempts=extract_with_fallback(u,allow_browser=True,limit=limit,region=region,progress=lambda msg:status.write(msg))
                    e=[str(err) for attempt in attempts for err in attempt['errors']]
                    st.write(attempts)
                else:
                    r,e=crawl(u,limit,region,lambda msg:status.write(msg),render=render,resume_queue=q,resume_seen=v,checkpoint=checkpoint)
                if search_recovery and not any(x.get('email') or x.get('phone') for x in r):
                    extra, search_errors = recover_indexed(u,region=region)
                    r = r + extra
                    e = list(e) + search_errors
                r=[dict(x,input_url=u) for x in r]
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

with st.expander('Import authorized saved HTML'):
    offline_file=st.file_uploader('Saved HTML',type=['html','htm'])
    offline_url=st.text_input('Original website URL',key='offline_url')
    offline_company=st.text_input('Company name',key='offline_company')
    if st.button('Extract saved HTML') and offline_file:
        try:
            imported=extract_html(offline_file.getvalue(),offline_url,offline_company,region)
            st.session_state[records_key]=st.session_state.get(records_key,[])+imported
            st.success(f'Added {len(imported)} records; existing records preserved.')
        except ValueError as exc: st.error(str(exc))

if records_key in st.session_state:
    verified_records=[verify_record(r, region=region, check_dns=not str(r.get('status','')).startswith('Imported HTML;')) for r in st.session_state[records_key]]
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
    clean=clean_contacts(export_records,region)
    companies=consolidate(export_records,region)
    st.download_button('Download useful contacts CSV',export_csv(clean),'useful_contacts.csv','text/csv')
    st.download_button('Download company summary CSV',export_csv(companies),'company_summary.csv','text/csv')
    recovered = merge_recovery(export_records, recover_contacts(export_records, region), region)
    st.caption(f'Secondary recovery: {len(recovered)} labelled contact candidates (not independently verified).')
    st.download_button('Download recovered contacts CSV',export_final(recovered),'ExtractFlow_recovered.csv','text/csv')
    st.download_button('Download final structured CSV',export_final(export_records + recovered),'ExtractFlow_Final.csv','text/csv')
    st.download_button('Download raw CSV',export_csv(export_records),'ExtractFlow_raw.csv','text/csv')
    st.download_button('Download JSON',export_json(export_records),'ExtractFlow_web_extraction.json','application/json')
    st.download_button('Download Excel',export_xlsx(export_records),'ExtractFlow_web_extraction.xlsx','application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    with st.expander('Errors and source limitations'): st.write(st.session_state.get(errors_key,[]))
    st.caption('Pause/resume is checkpoint-based: completed pages and pending URLs are saved so a stopped job can be resumed. A currently executing HTTP request completes before its checkpoint.')
