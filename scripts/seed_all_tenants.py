import os
import time
from seed_data import seed_tenant
from dotenv import load_dotenv

load_dotenv()

def seed_all():
    tenants = ['store_alpha', 'store_beta', 'store_gamma', 'store_delta', 'store_epsilon']
    
    print(f"[*] Starting bulk seeding for {len(tenants)} tenants...")
    
    for t in tenants:
        try:
            seed_tenant(t)
            print(f"[+] Finished seeding {t}")
            time.sleep(1) # Small delay to avoid connection spikes
        except Exception as e:
            print(f"[-] Failed to seed {t}: {e}")
            
    print("[+] Bulk seeding complete.")

if __name__ == "__main__":
    seed_all()
