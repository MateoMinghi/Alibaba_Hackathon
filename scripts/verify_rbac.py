import os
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

def verify_rbac():
    host = os.getenv("TIDB_HOST")
    port = os.getenv("TIDB_PORT", 4000)
    prefix = os.getenv("TIDB_CLUSTER_PREFIX")
    
    # We'll use store_alpha's user
    user_alpha = get_tenant_user(prefix, "store_alpha")
    password = "DefaultPassword123!"

    print(f"[*] Connecting as {user_alpha}...")
    try:
        conn = mysql.connector.connect(
            host=host,
            port=port,
            user=user_alpha,
            password=password,
            database="store_alpha"
        )
        cursor = conn.cursor()
        
        # 1. Show databases - should only see store_alpha and potentially information_schema
        print("[1] Executing: SHOW DATABASES")
        cursor.execute("SHOW DATABASES")
        dbs = [d[0] for d in cursor.fetchall()]
        print(f"    Visible Databases: {dbs}")
        
        # 2. Try to access store_beta - should FAIL
        print("[2] Executing: SELECT * FROM store_beta.orders LIMIT 1")
        try:
            cursor.execute("SELECT * FROM store_beta.orders LIMIT 1")
            print("    [!] ERROR: Security breach! Accessed store_beta.")
        except mysql.connector.Error as err:
            print(f"    [SUCCESS] Access Denied as expected: {err.msg}")

        cursor.close()
        conn.close()
    except Exception as e:
        print(f"[-] Error during RBAC verification: {e}")

if __name__ == "__main__":
    verify_rbac()
