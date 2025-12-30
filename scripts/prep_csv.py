import pandas as pd
import os

CSV_FILE = os.path.join(os.path.dirname(__file__), "de_tiles_bbox_only.csv")

def add_ids():
    if not os.path.exists(CSV_FILE):
        print(f"File not found: {CSV_FILE}")
        return

    print(f"Reading {CSV_FILE}...")
    df = pd.read_csv(CSV_FILE)

    # Check if 'id' exists
    if 'id' not in df.columns:
        print("Adding 'id' column...")
        # Insert 'id' at the start (0-based index)
        # range(1, len(df) + 1) -> 1, 2, 3...
        df.insert(0, 'id', range(1, len(df) + 1))
    else:
        print("'id' column already exists.")
        
    # Ensure 'scraped' exists and is standardized
    if 'scraped' not in df.columns:
        df['scraped'] = False
    
    # Save back
    print(f"Saving to {CSV_FILE}...")
    df.to_csv(CSV_FILE, index=False)
    print("Done.")

if __name__ == "__main__":
    add_ids()
