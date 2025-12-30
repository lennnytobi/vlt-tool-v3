
import pandas as pd
import io
from fastapi import UploadFile, HTTPException
from sqlmodel import Session, select
from typing import List, Dict, Any, Optional
from ..models import Lead, ImportBatch

class ImportService:
    def __init__(self, session: Session):
        self.session = session

    async def read_file_to_df(self, file: UploadFile) -> pd.DataFrame:
        if not file.filename.endswith(('.csv', '.xlsx', '.xls')):
            raise HTTPException(status_code=400, detail="Invalid file type. Only CSV or Excel allowed.")

        try:
            contents = await file.read()
            if file.filename.endswith('.csv'):
                # Try reading with default settings
                try:
                     df = pd.read_csv(io.BytesIO(contents))
                except:
                     # Fallback for common delimiter issues (semicolon)
                     df = pd.read_csv(io.BytesIO(contents), sep=';')
            else:
                df = pd.read_excel(io.BytesIO(contents))
            return df
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"Failed to read file: {str(e)}")

    async def get_preview(self, file: UploadFile, limit: int = 5) -> Dict[str, Any]:
        """
        Returns headers and first few rows for the user to map columns.
        """
        df = await self.read_file_to_df(file)
        
        # Replace NaN with None for JSON strings
        preview_data = df.head(limit).astype(object).where(pd.notnull(df), None).to_dict(orient='records')
        
        return {
            "headers": list(df.columns),
            "preview_rows": preview_data,
            "total_rows": len(df)
        }

    async def process_import(self, file: UploadFile, mapping: Dict[str, str]) -> Dict[str, Any]:
        """
        Process the import with the given mapping (User Column -> System Field).
        """
        df = await self.read_file_to_df(file)
        
        # Invert mapping to handle merges
        # target_field -> [source_headers]
        target_map = {}
        for header, field in mapping.items():
            if not field: continue
            if field not in target_map:
                target_map[field] = []
            target_map[field].append(header)
            
        # Handle Merges (specifically for 'notes' or generally)
        for field, headers in target_map.items():
            if len(headers) > 1:
                # If multiple columns mapped to 'notes', combine them
                if field == 'notes':
                    # function to join non-null values
                    def join_vals(row):
                        vals = [str(row[h]) for h in headers if pd.notnull(row[h]) and str(row[h]).strip() != '']
                        return " | ".join(vals)
                    df[field] = df.apply(join_vals, axis=1)
                    # Drop original source columns to avoid confusion? 
                    # Actually, we shouldn't drop usage of headers yet.
                else:
                    # For other fields (e.g. name), we can't really merge. Pick the first one.
                    # Or maybe user mapped two things to 'phone'? 
                    # Let's just create the column from the first one.
                    df[field] = df[headers[0]]
            else:
                # 1:1 mapping
                df[field] = df[headers[0]]

        # Now df has columns named after system fields.
        # 1. Check required fields
        required_cols = ['name', 'lat', 'lon']
        current_cols = df.columns
        missing = [col for col in required_cols if col not in target_map] # check if we mapped them
        if missing:
             raise HTTPException(status_code=400, detail=f"Missing required mapped columns: {missing}. Please map these fields.")

        # Create Batch
        batch = ImportBatch(filename=file.filename, lead_count=0)
        self.session.add(batch)
        self.session.commit()
        self.session.refresh(batch)
        
        count = 0
        skipped = 0
        error_count = 0
        
        # Convert to records
        # Only keep mapped columns to avoid junk
        mapped_keys = list(target_map.keys())
        # We also need to be careful: we added columns to df with system names.
        
        records = df[mapped_keys].to_dict(orient='records')
        
        valid_keys = Lead.__fields__.keys()
        
        for data in records:
            # Clean NANs
            data = {k: v for k, v in data.items() if pd.notnull(v)}
            
            name = data.get('name')
            address = data.get('address', "Unknown Address")
            if not name: continue 

            # Check duplication
            # Note: We check by Name+Address. 
            # If user provided 'id', we do NOT check by ID for existence (unless we want to support UPDATE).
            # Current logic: CREATE only. 
            # If ID provided, it tries to insert with that ID. If ID exists, integrity error.
            
            existing = self.session.exec(select(Lead).where(
                Lead.name == name, 
                Lead.address == address
            )).first()
            
            if not existing:
                try:
                    # Filter valid fields
                    filtered_data = {k: v for k, v in data.items() if k in valid_keys }
                    
                    if 'address' not in filtered_data: filtered_data['address'] = address
                    
                    # Default lead_types
                    if 'lead_types' not in filtered_data or not filtered_data['lead_types']:
                         filtered_data['lead_types'] = ["pv_dach"]
                    elif isinstance(filtered_data['lead_types'], str):
                         # Handle comma split
                         filtered_data['lead_types'] = [t.strip().lower() for t in filtered_data['lead_types'].split(',')]

                    # Handle Score
                    if 'score' in filtered_data:
                        try:
                            filtered_data['score'] = int(float(filtered_data['score'])) # handle "95.0" string
                        except:
                            filtered_data['score'] = 0

                    lead = Lead(**filtered_data)
                    lead.import_batch_id = batch.id
                    self.session.add(lead)
                    # We flush per row to catch integrity errors if ID is reused?
                    # Or mostly just batch it. Let's do batch commit at end, but try/except add.
                    # But verifying IDs requires flush.
                    if 'id' in filtered_data:
                        self.session.flush() 
                        
                    count += 1
                except Exception as e:
                    print(f"Row error: {e}")
                    self.session.rollback() # Rollback the flush if failed
                    error_count += 1
            else:
                skipped += 1
        
        batch.lead_count = count
        self.session.add(batch)
        self.session.commit()
        
        return {
            "message": "Import processed successfully",
            "batch_id": batch.id,
            "imported": count,
            "skipped": skipped,
            "errors": error_count
        }
