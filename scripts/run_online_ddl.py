import os
import mysql.connector
from dotenv import load_dotenv

load_dotenv()

def run_online_ddl(store_id):
    host = os.getenv("TIDB_HOST")
    port = os.getenv("TIDB_PORT", 4000)
    root_user = os.getenv("TIDB_ROOT_USER")
    root_password = os.getenv("TIDB_ROOT_PASSWORD")

    print(f"[*] Running Online DDL for {store_id}...")
    import time
    max_retries = 5
    retry_delay = 2
    conn = None
    for attempt in range(max_retries):
        try:
            conn = mysql.connector.connect(
                host=host,
                port=port,
                user=root_user,
                password=root_password,
                database=store_id,
                autocommit=True
            )
            break
        except mysql.connector.Error as err:
            if attempt < max_retries - 1:
                print(f"[*] Connection attempt {attempt + 1} failed: {err}. Retrying in {retry_delay}s...")
                time.sleep(retry_delay)
                retry_delay *= 2
            else:
                raise err
    cursor = conn.cursor()

    try:
        print(f"  - Adding column 'discount_pct' to table 'orders'...")
        cursor.execute("ALTER TABLE orders ADD COLUMN discount_pct DECIMAL(5,2) DEFAULT 0.00")
        print("[+] DDL completed successfully.")
    except Exception as e:
        print(f"[-] Error running DDL: {e}")
    finally:
        cursor.close()
        conn.close()

if __name__ == "__main__":
    import sys
    store = sys.argv[1] if len(sys.argv) > 1 else "store_alpha"
    run_online_ddl(store)
