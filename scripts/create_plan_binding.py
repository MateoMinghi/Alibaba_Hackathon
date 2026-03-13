import os
import mysql.connector
from dotenv import load_dotenv

load_dotenv()

def create_global_binding():
    host = os.getenv("TIDB_HOST")
    port = os.getenv("TIDB_PORT", 4000)
    root_user = os.getenv("TIDB_ROOT_USER")
    root_password = os.getenv("TIDB_ROOT_PASSWORD")

    print("[*] Creating Global Plan Binding...")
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

    # The query to bind
    query = """
    SELECT g.genre, COUNT(*)
    FROM order_items oi JOIN games g ON oi.game_id = g.game_id
    GROUP BY g.genre
    """
    
    # The hint-optimized query
    hinted_query = """
    SELECT /*+ HASH_AGG() USE_INDEX(oi, idx_game) */ g.genre, COUNT(*)
    FROM order_items oi JOIN games g ON oi.game_id = g.game_id
    GROUP BY g.genre
    """

    try:
        # Step 1: Create global cross-schema binding
        cursor.execute(f"CREATE GLOBAL BINDING FOR {query} USING {hinted_query}")
        print("[+] Global Binding created successfully.")
        
        # Step 2: Show bindings
        cursor.execute("SHOW GLOBAL BINDINGS")
        bindings = cursor.fetchall()
        print("[*] Current Global Bindings:")
        for b in bindings:
            print(f"    - Query: {b[0][:50]}... Status: {b[3]}")

    except Exception as e:
        print(f"[-] Error creating global binding: {e}")
    finally:
        cursor.close()
        conn.close()

if __name__ == "__main__":
    create_global_binding()
