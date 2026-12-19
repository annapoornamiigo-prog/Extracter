"""Consistent CSV, JSON and XLSX exports for ExtractFlow."""
from __future__ import annotations
import io, json, csv
from typing import Iterable, Mapping, Any
import pandas as pd

def records_frame(records: Iterable[Mapping[str, Any]]) -> pd.DataFrame:
    rows=[dict(r) for r in records]
    # Keep a stable column order while retaining any optional extracted fields.
    preferred=['type','name','designation','company','email','phone','linkedin','website','source','status']
    extras=[]
    for row in rows:
        for key in row:
            if key not in preferred and key not in extras: extras.append(key)
    columns=preferred+extras
    return pd.DataFrame(rows,columns=columns)

def export_csv(records: Iterable[Mapping[str, Any]]) -> bytes:
    return records_frame(records).to_csv(index=False).encode('utf-8-sig')

def export_json(records: Iterable[Mapping[str, Any]]) -> bytes:
    return records_frame(records).to_json(orient='records',indent=2,force_ascii=False).encode('utf-8')

def export_xlsx(records: Iterable[Mapping[str, Any]]) -> bytes:
    frame=records_frame(records)
    buf=io.BytesIO()
    with pd.ExcelWriter(buf,engine='openpyxl') as writer:
        frame.to_excel(writer,index=False,sheet_name='Extracted Data')
        ws=writer.sheets['Extracted Data']
        ws.freeze_panes='A2'
        ws.auto_filter.ref=ws.dimensions
        for cells in ws.columns:
            values=[len(str(cell.value or '')) for cell in cells[:200]]
            width=min(max(max(values,default=10)+2,12),60)
            ws.column_dimensions[cells[0].column_letter].width=width
    return buf.getvalue()
