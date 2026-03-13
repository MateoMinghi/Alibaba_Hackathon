import os
import time
import random
import mysql.connector
from dotenv import load_dotenv

load_dotenv()

def get_tenant_user(prefix, store_id):
    user_suffix = f"u_{store_id}"
    full_user_name = f"{prefix}.{user_suffix}"
    if len(full_user_name) > 32:
        max_id_len = 32 - len(prefix) - 4
        user_suffix = f"u_{store_id[:max_id_len]}"
        full_user_name = f"{prefix}.{user_suffix}"
    return full_user_name

def write_loop(store_id, duration_seconds=60):
    host = os.getenv("TIDB_HOST")
    port = os.getenv("TIDB_PORT", 4000)
    prefix = os.getenv("TIDB_CLUSTER_PREFIX")
    
    user = get_tenant_user(prefix, store_id)
    db = store_id

    print(f"[*] Starting write loop for {store_id} (Duration: {duration_seconds}s)...")
    
    max_retries = 5
    retry_delay = 2
    conn = None
    
    for attempt in range(max_retries):
        try:
            conn = mysql.connector.connect(
                host=host,
                port=port,
                user=user,
                password="DefaultPassword123!",
                database=db,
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

    end_time = time.time() + duration_seconds
    count = 0
    
    try:
        while time.time() < end_time:
            # Simulate a small write
            cursor.execute(
                "INSERT INTO orders (customer_id, total_amount, status) VALUES (%s, %s, %s)",
                (1, round(random.uniform(10, 100), 2), 'completed')
            )
            count += 1
            if count % 10 == 0:
                print(f"  - [{store_id}] Written {count} orders...")
            time.sleep(1) # Write every second
            
        print(f"[+] Write loop finished. Total writes: {count}")
    except Exception as e:
        print(f"[-] Error in write loop: {e}")
    finally:
        cursor.close()
        conn.close()

if __name__ == "__main__":
    import sys
    store = sys.argv[1] if len(sys.argv) > 1 else "store_beta"
    write_loop(store)
