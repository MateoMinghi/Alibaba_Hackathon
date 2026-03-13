import os
import mysql.connector
from mysql.connector import pooling
from dotenv import load_dotenv
from fastapi import HTTPException

load_dotenv()

TIDB_HOST = os.getenv("TIDB_HOST")
TIDB_PORT = int(os.getenv("TIDB_PORT", 4000))
PREFIX = os.getenv("TIDB_CLUSTER_PREFIX")

def get_tenant_user(prefix, store_id):
    # Matches the logic in scripts/provision_tenant.py
    user_suffix = f"u_{store_id}"
    full_user_name = f"{prefix}.{user_suffix}"
    if len(full_user_name) > 32:
        max_id_len = 32 - len(prefix) - 4
        user_suffix = f"u_{store_id[:max_id_len]}"
        full_user_name = f"{prefix}.{user_suffix}"
    return full_user_name

def get_tenant_config(store_id: str):
    # Dynamically generate config so new stores work immediately
    return {
        'user': get_tenant_user(PREFIX, store_id),
        'db': store_id
    }

# Connection pools per tenant
pools = {}

def get_connection(store_id: str):
    # Validation: In a real app, check a platform DB for valid store_ids
    # For the demo, we'll allow anything starting with "store_"
    if not store_id.startswith('store_'):
        raise HTTPException(status_code=404, detail='Unknown store')
    
    cfg = get_tenant_config(store_id)
    
    if store_id not in pools:
        try:
            pools[store_id] = pooling.MySQLConnectionPool(
                pool_name=f"pool_{store_id}",
                pool_size=5,
                host=TIDB_HOST,
                port=TIDB_PORT,
                user=cfg['user'],
                password="DefaultPassword123!", # Should be stored in secrets/env
                database=cfg['db']
            )
        except Exception as e:
            print(f"Error creating pool for {store_id}: {e}")
            raise HTTPException(status_code=500, detail="Database connection error")
            
    return pools[store_id].get_connection()
