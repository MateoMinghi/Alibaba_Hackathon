import os
import time
import mysql.connector
from dotenv import load_dotenv

load_dotenv()

def provision_tenant(store_id):
    host = os.getenv("TIDB_HOST")
    port = os.getenv("TIDB_PORT", 4000)
    root_user = os.getenv("TIDB_ROOT_USER")
    root_password = os.getenv("TIDB_ROOT_PASSWORD")
    prefix = os.getenv("TIDB_CLUSTER_PREFIX")

    db_name = store_id
    # TiDB/MySQL usernames have a 32-character limit.
    user_suffix = f"u_{store_id}"
    full_user_name = f"{prefix}.{user_suffix}"
    
    if len(full_user_name) > 32:
        # Truncate store_id if still too long
        max_id_len = 32 - len(prefix) - 4 # 4 for '.', 'u', '_'
        user_suffix = f"u_{store_id[:max_id_len]}"
        full_user_name = f"{prefix}.{user_suffix}"
        
    user_name = full_user_name
    user_password = "DefaultPassword123!" 

    print(f"[*] Provisioning tenant: {store_id}...")

    # Retry logic for connection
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
                retry_delay *= 2 # Exponential backoff
            else:
                print(f"[-] Failed to connect to TiDB after {max_retries} attempts.")
                raise err

    cursor = conn.cursor()

    try:
        # 1. Create Database
        print(f"Creating database {db_name}...")
        cursor.execute(f"CREATE DATABASE IF NOT EXISTS {db_name}")

        # 2. Create Tables
        print("Creating tables...")
        with open("db/tenant_schema.sql", "r") as f:
            schema_sql = f.read().replace("{db_name}", db_name)
            # cursor.execute doesn't support multiple statements, split them
            for statement in schema_sql.split(";"):
                if statement.strip():
                    cursor.execute(statement)

        # 3. Create User and Grant Permissions
        print(f"Creating user {user_name}...")
        try:
            cursor.execute(f"CREATE USER '{user_name}'@'%' IDENTIFIED BY '{user_password}'")
        except mysql.connector.Error as err:
            if err.errno == 1396: # User already exists
                print(f"User {user_name} already exists.")
            else:
                raise err

        print(f"Granting permissions to {user_name}...")
        cursor.execute(f"GRANT SELECT, INSERT, UPDATE ON {db_name}.* TO '{user_name}'@'%'")

        # 4. Create Views
        print("Creating views...")
        with open("db/tenant_views.sql", "r") as f:
            views_sql = f.read().replace("{db_name}", db_name)
            for statement in views_sql.split(";"):
                if statement.strip():
                    cursor.execute(statement)

        # 5. Enable TiFlash Replicas
        print("Enabling TiFlash replicas...")
        cursor.execute(f"ALTER TABLE {db_name}.games SET TIFLASH REPLICA 1")
        cursor.execute(f"ALTER TABLE {db_name}.orders SET TIFLASH REPLICA 1")
        cursor.execute(f"ALTER TABLE {db_name}.order_items SET TIFLASH REPLICA 1")

        print(f"[+] Tenant {store_id} provisioned successfully!")
        print(f"    DB: {db_name}")
        print(f"    User: {user_name}")

    except Exception as e:
        print(f"[-] Error provisioning tenant {store_id}: {e}")
    finally:
        cursor.close()
        conn.close()

if __name__ == "__main__":
    import sys
    if len(sys.argv) < 2:
        print("Usage: python provision_tenant.py <store_id>")
    else:
        provision_tenant(sys.argv[1])
