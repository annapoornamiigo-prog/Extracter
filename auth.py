"""Single-password gate for a small private ExtractFlow deployment.
For multi-user production, replace with SSO/OIDC and per-user authorization.
"""
import hmac, os
import streamlit as st

def require_login():
    production=os.getenv('EXTRACTFLOW_ENV','').lower()=='production'
    expected=os.getenv('EXTRACTFLOW_PASSWORD','')
    if production and not expected:
        st.error('Deployment is misconfigured: set EXTRACTFLOW_PASSWORD in the hosting provider.')
        st.stop()
    if not expected:
        return
    if st.session_state.get('extractflow_authenticated'):
        return
    st.title('ExtractFlow sign in')
    supplied=st.text_input('Application password',type='password')
    if st.button('Sign in',type='primary'):
        if hmac.compare_digest(supplied,expected):
            st.session_state['extractflow_authenticated']=True
            st.rerun()
        else:
            st.error('Incorrect password.')
    st.stop()
