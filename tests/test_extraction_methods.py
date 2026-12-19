from unittest.mock import patch
from extraction_methods import extract_with_fallback

def test_preserve_success():
    with patch('extraction_methods.extract',return_value=([{'email':'test@example.org'}],[])) as run:
        rows,attempts=extract_with_fallback('https://example.org',allow_browser=True)
        assert len(rows)==1 and run.call_count==1

def test_policy_block_no_retry():
    with patch('extraction_methods.extract',return_value=([],['HTTP 403'])) as run:
        rows,attempts=extract_with_fallback('https://example.org',allow_browser=True)
        assert not rows and run.call_count==1

def test_empty_success_browser_fallback():
    with patch('extraction_methods.extract',side_effect=[([],[]),([{'email':'test@example.org'}],[])]) as run:
        rows,attempts=extract_with_fallback('https://example.org',allow_browser=True)
        assert len(rows)==1 and run.call_count==2
        assert run.call_args.kwargs['render']=='browser'
