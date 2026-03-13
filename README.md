# GameVault Corp - Multi-Tenant Storefront

Implementation of the hackathon plan for Alibaba Cloud + TiDB.

## Structure

- `api/`: FastAPI backend with tenant routing and Qwen AI integration.
- `db/`: SQL templates for schemas and views.
- `scripts/`:
  - `provision_tenant.py`: Automated tenant onboarding (RBAC, Views, TiFlash).
  - `setup_all_tenants.py`: Initial setup of 5 tenants + platform DB.
  - `seed_data.py`: Populates tenants with 100+ games, 50+ customers, 200+ orders.
  - `create_plan_binding.py`: Module 2 demo (Cross-schema plan binding).
  - `write_loop.py` & `run_online_ddl.py`: Module 4 demo (Online Schema Change).

## Setup

1. **Install dependencies**:
   ```bash
   pip install fastapi uvicorn mysql-connector-python python-dotenv openai
   ```

2. **Configure Environment**:
   Copy `.env.template` to `.env` and fill in your TiDB Cloud and Alibaba Model Studio credentials.

3. **Initialize Tenants**:
   ```bash
   python scripts/setup_all_tenants.py
   ```

4. **Seed Data**:
   ```bash
   # Repeat for each store (alpha, beta, gamma, delta, epsilon)
   python scripts/seed_data.py store_alpha
   ```

## Demo Modules

### Module 1: Provisioning
Run `python scripts/provision_tenant.py store_zeta`. Target: < 60 seconds.

### Module 2: Plan Binding
Run `python scripts/create_plan_binding.py`. Verify with `EXPLAIN` on any tenant.

### Module 3: TiFlash HTAP
Already enabled by `provision_tenant.py`. Confirm status in TiDB:
```sql
SELECT * FROM information_schema.tiflash_replica;
```

### Module 4: Online DDL
1. Terminal 1: `python scripts/write_loop.py store_beta`
2. Terminal 2: `python scripts/run_online_ddl.py store_alpha`
3. Observe Terminal 1 continues without errors.

## API Usage

Run the server:
```bash
uvicorn api.main:app --reload
```

Endpoints:
- `GET /api/{store_id}/health`: Check DB connectivity.
- `POST /api/{store_id}/purchase`: Record a new order.
- `GET /api/{store_id}/recommend/{customer_id}`: AI-powered recommendations.
