from provision_tenant import provision_tenant
import os
from dotenv import load_dotenv
import mysql.connector

load_dotenv()

def get_connection():
    host = os.getenv("TIDB_HOST")
    port = os.getenv("TIDB_PORT", 4000)
    root_user = os.getenv("TIDB_ROOT_USER")
    root_password = os.getenv("TIDB_ROOT_PASSWORD")
    
    max_retries = 5
    retry_delay = 2
    
    for attempt in range(max_retries):
        try:
            conn = mysql.connector.connect(
                host=host,
                port=port,
                user=root_user,
                password=root_password,
                autocommit=True
            )
            return conn
        except mysql.connector.Error as err:
            if attempt < max_retries - 1:
                print(f"[*] Connection attempt {attempt + 1} failed: {err}. Retrying in {retry_delay}s...")
                import time
                time.sleep(retry_delay)
                retry_delay *= 2
            else:
                raise err

def setup_platform():
    print("[*] Setting up platform database...")
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("CREATE DATABASE IF NOT EXISTS platform")
    cursor.close()
    conn.close()
    print("[+] Platform database created.")

def setup_quickbi_reader():
    host = os.getenv("TIDB_HOST")
    port = os.getenv("TIDB_PORT", 4000)
    root_user = os.getenv("TIDB_ROOT_USER")
    root_password = os.getenv("TIDB_ROOT_PASSWORD")
    prefix = os.getenv("TIDB_CLUSTER_PREFIX")
    
    reader_user = f"{prefix}.quickbi_reader"
    reader_password = "QuickBIReaderPassword123!"

    print(f"[*] Setting up QuickBI reader user: {reader_user}")
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(f"CREATE USER IF NOT EXISTS '{reader_user}'@'%' IDENTIFIED BY '{reader_password}'")
    except:
        pass
    
    tenants = ['store_alpha', 'store_beta', 'store_gamma', 'store_delta', 'store_epsilon']
    for t in tenants:
        try:
            cursor.execute(f"GRANT SELECT ON {t}.sales_by_genre TO '{reader_user}'@'%'")
            cursor.execute(f"GRANT SELECT ON {t}.top_titles_this_week TO '{reader_user}'@'%'")
            cursor.execute(f"GRANT SELECT ON {t}.daily_revenue TO '{reader_user}'@'%'")
        except mysql.connector.Error as err:
            print(f"[!] Warning: Could not grant permissions for tenant {t}: {err}")
    
    cursor.close()
    conn.close()
    print("[+] QuickBI reader user setup complete.")

if __name__ == "__main__":
    setup_platform()
    tenants = ['store_alpha', 'store_beta', 'store_gamma', 'store_delta', 'store_epsilon']
    for t in tenants:
        provision_tenant(t)
        import time
        time.sleep(1) # Small delay between tenants
    setup_quickbi_reader()
