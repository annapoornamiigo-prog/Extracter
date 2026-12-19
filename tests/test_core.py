import os
import json
import tempfile
import unittest
from pathlib import Path

from engine import parse, dedup, safe_url, parse_pdf_text
from verification import verify_email, verify_phone
from exporters import export_csv, export_json, export_xlsx

class CoreTests(unittest.TestCase):
    def test_schema_person_and_company_extraction(self):
        html = '''<html><script type="application/ld+json">
        {"@context":"https://schema.org","@type":"Organization","name":"Example Labs","email":"info@example.org"}
        </script><script type="application/ld+json">
        {"@context":"https://schema.org","@type":"Person","name":"Asha Rao","jobTitle":"Quality Manager"}
        </script></html>'''
        rows, links = parse(html, "https://example.org/about")
        self.assertTrue(any(x["type"] == "company" and x["name"] == "Example Labs" for x in rows))
        self.assertTrue(any(x["type"] == "person" and x["name"] == "Asha Rao" for x in rows))

    def test_directory_table_extracts_people_and_contacts(self):
        html = """<table><tr><th>Name</th><th>Designation</th><th>Email</th><th>Phone</th></tr>
        <tr><td>Asha Rao</td><td>Quality Manager</td><td>asha@example.org</td><td>+91 9876543210</td></tr></table>"""
        rows, _ = parse(html, "https://example.org/team")
        people = [r for r in rows if r["type"] == "person"]
        self.assertTrue(any(r["name"] == "Asha Rao" and r["designation"] == "Quality Manager" for r in people))
        self.assertTrue(any(r["type"] == "email" and r["email"] == "asha@example.org" for r in rows))
        self.assertTrue(any(r["type"] == "phone" for r in rows))

    def test_plain_and_mailto_email(self):
        rows, _ = parse('<p>sales@example.org</p><a href="mailto:info@example.org">Contact</a>', 'https://example.org')
        self.assertTrue({'sales@example.org','info@example.org'}.issubset({r['email'] for r in rows}))

    def test_general_website_content_extraction(self):
        html = """<html><head><title>Example site</title><meta name="description" content="Company description"></head>
        <body><h1>Welcome</h1><table><tr><th>Name</th><th>Role</th></tr><tr><td>Asha</td><td>Manager</td></tr></table>
        <a href="/contact">Contact</a><img src="/logo.png" alt="Company logo"></body></html>"""
        rows, links = parse(html, "https://example.org/")
        kinds = {r["type"] for r in rows}
        self.assertTrue({"page","heading","table_row","link","image","metadata"}.issubset(kinds))
        self.assertIn("https://example.org/contact", links)
        table_rows = [r for r in rows if r["type"] == "table_row"]
        self.assertTrue(any("Asha" in r["website"] for r in table_rows))

    def test_phone_extraction_prefers_explicit_contact_numbers(self):
        html = """<p>Founded in 1998, reference 1234567890, call +1 415-555-2671</p>
        <a href="tel:+14155552671">Call us</a>"""
        rows, _ = parse(html, "https://example.org/")
        phone_rows = [r["phone"] for r in rows if r["type"] == "phone"]
        self.assertIn("+14155552671", phone_rows)
        self.assertNotIn("+911234567890", phone_rows)

    def test_pdf_text_records_keep_page_source(self):
        rows = parse_pdf_text("Contact us at info@example.org\\fSecond page content", "https://example.org/report.pdf")
        self.assertTrue(any(r["type"] == "pdf_page_text" and "Contact us" in r["name"] for r in rows))
        self.assertTrue(any(r["type"] == "email" and r["email"] == "info@example.org" for r in rows))
        self.assertTrue(all(r["source"] == "https://example.org/report.pdf" for r in rows))

    def test_csv_json_xlsx_exports_preserve_same_records(self):
        records = [{"type":"email","email":"info@example.org","source":"https://example.org"},
                   {"type":"table_row","name":"Directory","website":'{"cells":["Asha","Manager"]}',"source":"https://example.org"}]
        csv_data = export_csv(records).decode("utf-8-sig")
        json_data = export_json(records).decode("utf-8")
        xlsx_data = export_xlsx(records)
        self.assertIn("info@example.org", csv_data)
        self.assertIn("info@example.org", json_data)
        self.assertGreater(len(xlsx_data), 1000)
        self.assertEqual(len(json.loads(json_data)), 2)

    def test_export_roundtrip_all_fields(self):
        import io
        import csv
        from openpyxl import load_workbook
        records = [
            {"type":"table_row","name":"Directory – 日本","website":'{"cells":["Asha","Manager"]}',"source":"https://example.org"},
            {"type":"phone","phone":"+919876543210","source":"https://example.org","status":"Published"},
            {"type":"product","name":"Sensor","company":"Example","custom_field":"00123"}
        ]
        csv_rows=list(csv.DictReader(io.StringIO(export_csv(records).decode("utf-8-sig"))))
        json_rows=json.loads(export_json(records))
        ws=load_workbook(io.BytesIO(export_xlsx(records)),data_only=True).active
        values=list(ws.values)
        excel_rows=[dict(zip(values[0],r)) for r in values[1:]]
        self.assertEqual(len(csv_rows),len(records))
        self.assertEqual(len(json_rows),len(records))
        self.assertEqual(len(excel_rows),len(records))
        for i,record in enumerate(records):
            for key,value in record.items():
                self.assertEqual(csv_rows[i][key],value)
                self.assertEqual(json_rows[i][key],value)
                self.assertEqual(excel_rows[i][key],value)

    def test_social_platform_fields(self):
        links={"linkedin":"https://www.linkedin.com/company/example","instagram":"https://www.instagram.com/example/","facebook":"https://www.facebook.com/example","twitter":"https://x.com/example","youtube":"https://www.youtube.com/@example","whatsapp":"https://wa.me/1234567890","tiktok":"https://www.tiktok.com/@example","pinterest":"https://www.pinterest.com/example","threads":"https://www.threads.net/@example"}
        html="".join(f'<a href="{url}">{key}</a>' for key,url in links.items())
        rows,_=parse(html,"https://example.org")
        for key,url in links.items():
            self.assertTrue(any(r.get(key)==url for r in rows),key)

    def test_dedup(self):
        row = {"type":"person","name":"Asha Rao","source":"https://example.org"}
        self.assertEqual(len(dedup([row,row.copy()])), 1)

    def test_reject_malformed_url_port(self):
        with self.assertRaises(ValueError):
            safe_url("https://example.org:41%2061%20691%200014/contact")

    def test_reject_non_http_scheme(self):
        with self.assertRaises(ValueError):
            safe_url("file:///etc/passwd")

    def test_email_syntax(self):
        self.assertEqual(verify_email("bad-email", check_dns=False)["status"], "invalid_format")
        self.assertEqual(verify_email("team@example.org", check_dns=False)["status"], "syntax_valid")

    def test_phone_result_is_not_claimed_as_ownership(self):
        result = verify_phone("+14155552671", "US")
        self.assertIn(result["status"], ("valid_format","invalid_format"))
        self.assertIn("does not prove reachability", result["meaning"])

if __name__ == "__main__":
    unittest.main()


def test_cloudflare_challenge_detection():
    import httpx
    import pytest
    from engine import check_challenge, WebsiteChallengeError
    with pytest.raises(WebsiteChallengeError, match='BLOCKED_CHALLENGE'):
        check_challenge(httpx.Response(403, headers={'cf-mitigated':'challenge'}))
    check_challenge(httpx.Response(200))
    check_challenge(httpx.Response(403))


def test_offline_html_import_cli(tmp_path, monkeypatch):
    import csv, sys
    from import_html import main
    source=tmp_path/'fixture.html'
    source.write_text('<html><title>Seven Star fixture</title><body><a href="mailto:info@omansevenstar.com">Email</a><a href="tel:+96890155212">Phone</a><a href="https://wa.me/96891285602">WhatsApp</a></body></html>')
    output=tmp_path/'output.csv'
    monkeypatch.setattr(sys,'argv',['import_html',str(source),'--url','https://omansevenstar.com/','--company','Seven Star LLC','--region','OM','--output',str(output)])
    main()
    with output.open(encoding='utf-8-sig',newline='') as f:
        rows=list(csv.DictReader(f))
    assert any(r['email']=='info@omansevenstar.com' for r in rows)
    assert any(r['phone']=='+96890155212' for r in rows)
    assert any('wa.me/96891285602' in r['whatsapp'] for r in rows)
    assert all(r['company']=='Seven Star LLC' and r['source']=='https://omansevenstar.com/' for r in rows)
