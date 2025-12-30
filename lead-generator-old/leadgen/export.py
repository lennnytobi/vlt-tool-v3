import csv
import openpyxl
from pathlib import Path
from typing import List, Optional

from .db import get_db, get_db_path

def export_leads(format: str, output_file: str):
    """
    Export leads to CSV or XLSX.
    """
    query = """
    SELECT 
        name, 
        lat, 
        lon, 
        address_raw as address, 
        phone, 
        website, 
        industry, 
        source, 
        source_id
    FROM lead_pool
    ORDER BY id ASC
    """
    
    with get_db() as conn:
        rows = conn.execute(query).fetchall()
    
    if not rows:
        print("No leads to export.")
        return

    # Convert to list of dicts or just headers+rows
    headers = list(rows[0].keys())
    data = [list(row) for row in rows]
    
    out_path = Path(output_file)
    
    if format == "csv":
        with open(out_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(headers)
            writer.writerows(data)
        print(f"Exported {len(data)} leads to {out_path}")
        
    elif format == "xlsx":
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.append(headers)
        for row in data:
            ws.append(row)
        wb.save(out_path)
        print(f"Exported {len(data)} leads to {out_path}")
        
    else:
        print(f"Unknown format: {format}")
