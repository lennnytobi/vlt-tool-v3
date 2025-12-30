import sqlite3
import time
import threading
from leadgen.db import nuclear_reset, init_db

# 1. Initialize DB
init_db()

# 2. Simulate Datasette holding a read lock (or just an open connection)
def hold_lock():
    conn = sqlite3.connect("leads.db")
    cursor = conn.cursor()
    cursor.execute("SELECT count(*) FROM lead_pool")
    print("Lock holder: Reading...")
    time.sleep(5) # Hold it open
    conn.close()

t = threading.Thread(target=hold_lock)
t.start()
time.sleep(1)

# 3. Try nuclear reset while locked
print("Attempting nuclear reset...")
try:
    nuclear_reset()
    print("Reset Success")
except Exception as e:
    print(f"Reset Failed: {e}")

t.join()
