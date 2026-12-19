# ExtractFlow Web Extractor — submission guide

Download the modular-extraction branch ZIP and extract it. Use Python 3.11.

## macOS
```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

## Windows PowerShell
```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Open the local URL printed by Streamlit. Select Web Extractor, enter a company website, choose the phone country, and optionally enable search-based contact recovery. Run extraction and download the final structured CSV. Indexed contacts are candidates, not verified ownership. Do not bypass website restrictions.

## Verified benchmark
Offline replay of 3311 original records recovered one unique phone and one fax; combined output 3313 records. Original extraction engines preserved. Search dependency installation passed; live search recovery and latest end-to-end UI validation remain pending. This is a prototype, not a claim of universal extraction accuracy or production security.
