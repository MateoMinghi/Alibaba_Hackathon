# GameVault Corp — Implementation Plan (Scenario A)
**Multi-Tenant Video Game Storefront with AI Recommendations**
*Alibaba Cloud + TiDB Hackathon · 6 Hours · 3 Developers*

---

## 1. Project Overview & Goals

GameVault Corp is a white-label e-commerce platform for independent video game stores. Each store is a fully isolated tenant on a shared TiDB cluster, combining real-time transactional processing (TiKV) with columnar analytics (TiFlash) and LLM-powered game recommendations via Alibaba Cloud's Qwen-Plus model.

| | |
|---|---|
| **Scenario** | A — GameVault Corp: Multi-Tenant Video Game Storefront with AI Recommendations |
| **Duration** | 6-hour hackathon build. Demo is 5 minutes, live — no pre-recorded video. |
| **Team split** | 1 infra/DB · 1 backend API · 1 AI/analytics |

### 1.1 Mandatory Deliverables (binary pass/fail — must complete to exceed 60 pts)

- **Module 1** — 5 tenant schemas provisioned; automated script adds 6th tenant in < 60 seconds; RBAC cross-tenant ACCESS DENIED verified **[30 pts]**
- **Module 3** — TiFlash HTAP replicas enabled on analytical tables; EXPLAIN shows `cop[tiflash]`; Quick BI routes through TiFlash **[30 pts]**

### 1.2 Optional Deliverables (extra points)

- **Module 2** — Cross-schema plan binding: GLOBAL BINDING for a common query, same plan reused across tenants **[20 pts]**
- **Module 4** — Online Schema Change: ADD COLUMN while another tenant writes, zero downtime **[20 pts]**
- **Qwen AI Quality** — Contextually coherent recommendations stored in TiDB as JSON **[15 pts]**
- **Quick BI Dashboard** — 3 live charts, tenant isolation visual test **[10 pts]**
- **Write API Correctness** — POST `/api/{store_id}/purchase` routes to correct tenant; invalid ID returns 4xx **[10 pts]**
- **Code Quality** — Clean routing, no hardcoded credentials, connection pooling, scalability explanation **[10 pts]**

---

## 2. System Architecture

| Layer | Technology | Responsibility |
|---|---|---|
| Data | TiDB Cloud Starter | Multi-tenant schemas, TiFlash HTAP, RBAC, SQL Views |
| Application | Alibaba Cloud ECS (Python/Node.js) | REST API, tenant routing by `store_id`, per-tenant DB users |
| AI | Model Studio — Qwen-Plus | LLM game recommendations from structured purchase history JSON |
| Analytics | Quick BI | 3 live dashboards per tenant, reads from SQL views via TiDB public endpoint |

### 2.1 Network Topology

Three distinct connection paths:

- **ECS → TiDB Cloud**: VPC outbound TCP 4000, ECS public IP allowlisted in TiDB Cloud firewall. App uses per-tenant DB user so queries are schema-scoped automatically.
- **Quick BI → TiDB Cloud**: Quick BI is a managed SaaS outside your VPC. Add Quick BI egress IPs to TiDB Cloud allowlist. Use a dedicated read-only user (`quickbi_reader`) with SELECT only on views.
- **ECS → Qwen API**: Pure HTTPS (TCP 443) from ECS. No VPC config needed. Set `DASHSCOPE_API_KEY` env var. Base URL: `https://dashscope-intl.aliyuncs.com/compatible-mode/v1`

### 2.2 Alibaba Cloud Infrastructure

| Resource | Configuration |
|---|---|
| VPC | CIDR 10.0.0.0/16 — Singapore region recommended |
| vSwitch | Subnet 10.0.1.0/24 in the deployment AZ |
| Security Group (Inbound) | TCP 22 (SSH, team IPs only), TCP 80/443 (app API) |
| Security Group (Outbound) | TCP 4000 (TiDB Cloud), TCP 443 (Qwen HTTPS) |
| ECS Instance | Ubuntu 22.04, 4 vCPU / 8 GB RAM (ecs.c7.xlarge), Elastic IP |
| Runtime | Python 3.11 or Node.js 20 |
| RAM User | Scoped to ECS + Model Studio. Never use root credentials. |

---

## 3. Database Schema (Per-Store)

Each store gets its own TiDB database (schema). All 5 stores share an identical table structure. A sixth `platform` database holds cross-tenant metadata. Use `AUTO_RANDOM` on high-write primary keys (`orders`, `order_items`) to distribute inserts across TiKV regions and prevent write hotspots.

### 3.1 Schema Naming Convention

```sql
CREATE DATABASE store_alpha;
CREATE DATABASE store_beta;
CREATE DATABASE store_gamma;
CREATE DATABASE store_delta;
CREATE DATABASE store_epsilon;

-- Shared platform metadata
CREATE DATABASE platform;
```

### 3.2 Table: `games` — Per-store product catalog

| Column | Type | Notes |
|---|---|---|
| `game_id` | `BIGINT AUTO_RANDOM PRIMARY KEY` | Distributed PK — no write hotspot |
| `title` | `VARCHAR(255) NOT NULL` | Game title |
| `genre` | `ENUM('Action','RPG','Strategy','Sports','Indie','Horror')` | 6 required genres |
| `platform` | `VARCHAR(100)` | e.g. PC, PS5, Xbox, Switch |
| `price` | `DECIMAL(10,2) NOT NULL` | Retail price |
| `release_date` | `DATE` | Release date |
| `stock` | `INT DEFAULT 0` | Current inventory count |

```sql
CREATE TABLE store_alpha.games (
  game_id      BIGINT       AUTO_RANDOM PRIMARY KEY,
  title        VARCHAR(255) NOT NULL,
  genre        ENUM('Action','RPG','Strategy','Sports','Indie','Horror') NOT NULL,
  platform     VARCHAR(100),
  price        DECIMAL(10,2) NOT NULL,
  release_date DATE,
  stock        INT DEFAULT 0
);
```

### 3.3 Table: `customers` — Customer records scoped to each store

| Column | Type | Notes |
|---|---|---|
| `customer_id` | `BIGINT AUTO_RANDOM PRIMARY KEY` | Distributed PK |
| `name` | `VARCHAR(255) NOT NULL` | Full name |
| `email` | `VARCHAR(255) UNIQUE NOT NULL` | Unique per store |
| `registered_at` | `DATETIME DEFAULT NOW()` | Registration timestamp |
| `last_active` | `DATETIME` | Last activity timestamp |

```sql
CREATE TABLE store_alpha.customers (
  customer_id   BIGINT       AUTO_RANDOM PRIMARY KEY,
  name          VARCHAR(255) NOT NULL,
  email         VARCHAR(255) UNIQUE NOT NULL,
  registered_at DATETIME DEFAULT NOW(),
  last_active   DATETIME
);
```

### 3.4 Table: `orders` — Transaction records per store

| Column | Type | Notes |
|---|---|---|
| `order_id` | `BIGINT AUTO_RANDOM PRIMARY KEY` | AUTO_RANDOM — high write volume |
| `customer_id` | `BIGINT NOT NULL` | FK → customers.customer_id |
| `total_amount` | `DECIMAL(10,2) NOT NULL` | Sum of all line items |
| `status` | `ENUM('pending','completed','cancelled','refunded')` | Order lifecycle |
| `ordered_at` | `DATETIME DEFAULT NOW()` | Order creation timestamp |

```sql
CREATE TABLE store_alpha.orders (
  order_id     BIGINT        AUTO_RANDOM PRIMARY KEY,
  customer_id  BIGINT        NOT NULL,
  total_amount DECIMAL(10,2) NOT NULL,
  status       ENUM('pending','completed','cancelled','refunded') DEFAULT 'pending',
  ordered_at   DATETIME      DEFAULT NOW(),
  INDEX idx_customer  (customer_id),
  INDEX idx_ordered_at (ordered_at)
);
```

### 3.5 Table: `order_items` — Line items per order

| Column | Type | Notes |
|---|---|---|
| `item_id` | `BIGINT AUTO_RANDOM PRIMARY KEY` | AUTO_RANDOM — very high write volume |
| `order_id` | `BIGINT NOT NULL` | FK → orders.order_id |
| `game_id` | `BIGINT NOT NULL` | FK → games.game_id |
| `quantity` | `INT NOT NULL DEFAULT 1` | Units purchased |
| `unit_price` | `DECIMAL(10,2) NOT NULL` | Price at time of purchase |

```sql
CREATE TABLE store_alpha.order_items (
  item_id    BIGINT        AUTO_RANDOM PRIMARY KEY,
  order_id   BIGINT        NOT NULL,
  game_id    BIGINT        NOT NULL,
  quantity   INT           NOT NULL DEFAULT 1,
  unit_price DECIMAL(10,2) NOT NULL,
  INDEX idx_order (order_id),
  INDEX idx_game  (game_id)
);
```

### 3.6 Table: `recommendations` — Qwen output per customer

| Column | Type | Notes |
|---|---|---|
| `rec_id` | `BIGINT AUTO_RANDOM PRIMARY KEY` | Distributed PK |
| `customer_id` | `BIGINT NOT NULL` | FK → customers.customer_id |
| `game_ids` | `JSON` | Array of recommended game IDs |
| `qwen_reasoning` | `TEXT` | Full Qwen JSON response |
| `generated_at` | `DATETIME DEFAULT NOW()` | When recommendation was generated |

```sql
CREATE TABLE store_alpha.recommendations (
  rec_id         BIGINT   AUTO_RANDOM PRIMARY KEY,
  customer_id    BIGINT   NOT NULL,
  game_ids       JSON,
  qwen_reasoning TEXT,
  generated_at   DATETIME DEFAULT NOW(),
  INDEX idx_customer (customer_id)
);
```

---

## 4. TiDB Cloud Configuration — Four Core Modules

### 4.1 Module 1: Rapid Multi-Tenant Schema Provisioning ⚠️ MANDATORY — 30 pts

The provisioning script must create all required objects for a new tenant end-to-end. Target: 6th tenant onboarded in under 60 seconds live during the demo.

Each run of the provisioning script creates:
- 1 database (e.g. `CREATE DATABASE store_zeta`)
- 5 tables with correct structure and `AUTO_RANDOM` PKs
- 1 database user with cluster prefix (e.g. `{prefix}.user_store_zeta`)
- `GRANT SELECT, INSERT, UPDATE ON store_zeta.*` to the new user
- 3 SQL views for analytics (`sales_by_genre`, `top_titles_this_week`, `daily_revenue`)
- TiFlash replicas on `games`, `orders`, `order_items`

**RBAC verification (required for demo):**

```sql
-- Logged in as {prefix}.user_store_alpha:
SHOW DATABASES;                   -- must show ONLY store_alpha
SELECT * FROM store_beta.orders;  -- must return ACCESS DENIED
```

### 4.2 Module 2: Cross-Schema Plan Binding — 20 pts

Bind an optimized execution plan once so all tenant schemas reuse the same efficient plan, regardless of per-tenant data distribution differences.

```sql
-- Step 1: Identify the optimal plan
EXPLAIN SELECT g.genre, COUNT(*)
FROM order_items oi JOIN games g ON oi.game_id = g.game_id
GROUP BY g.genre;

-- Step 2: Create global cross-schema binding (TiDB 7.x+)
CREATE GLOBAL BINDING FOR
  SELECT g.genre, COUNT(*)
  FROM order_items oi JOIN games g ON oi.game_id = g.game_id
  GROUP BY g.genre
USING
  SELECT /*+ HASH_AGG() USE_INDEX(oi, idx_game) */ g.genre, COUNT(*)
  FROM order_items oi JOIN games g ON oi.game_id = g.game_id
  GROUP BY g.genre;
```

During demo: run `EXPLAIN` in both `store_alpha` and `store_beta`, show the GLOBAL BINDING appears in both outputs. Explain that this prevents plan regression as tenant count grows.

### 4.3 Module 3: TiFlash HTAP ⚠️ MANDATORY — 30 pts

Enable TiFlash columnar replicas on analytical tables. Quick BI queries must route to TiFlash while transactional writes continue on TiKV — the two engines do not compete.

```sql
-- Enable TiFlash on analytical tables (repeat for every store schema)
ALTER TABLE store_alpha.games       SET TIFLASH REPLICA 1;
ALTER TABLE store_alpha.orders      SET TIFLASH REPLICA 1;
ALTER TABLE store_alpha.order_items SET TIFLASH REPLICA 1;

-- Wait 2–5 minutes, then verify AVAILABLE = 1
SELECT TABLE_NAME, REPLICA_COUNT, AVAILABLE
FROM information_schema.tiflash_replica
WHERE TABLE_SCHEMA = 'store_alpha';

-- Confirm analytical queries route to TiFlash (look for cop[tiflash])
EXPLAIN SELECT g.genre, COUNT(*)
FROM order_items oi JOIN games g ON oi.game_id = g.game_id
GROUP BY g.genre;
```

> ⚠️ **Enable TiFlash early (Hour 1–2).** It takes 2–5 minutes for `AVAILABLE = 1`. Querying before it's ready causes TiKV fallback — your EXPLAIN won't show `cop[tiflash]`.

### 4.4 Module 4: Online Schema Change — 20 pts

Demonstrate TiDB's non-blocking DDL: add a column to one tenant while another tenant is actively writing. No downtime, no errors.

```sql
-- 1. Start a write loop to store_beta in a separate terminal (simulating active tenant)
-- 2. In another session, alter store_alpha:
ALTER TABLE store_alpha.orders ADD COLUMN discount_pct DECIMAL(5,2) DEFAULT 0.00;

-- 3. Show the write loop continued uninterrupted
-- 4. Verify new column exists with default on existing rows:
SELECT order_id, discount_pct FROM store_alpha.orders LIMIT 5;
```

---

## 5. SQL Views for Quick BI (Per-Tenant Analytics)

Quick BI must read from SQL views, never from raw tables. Views encapsulate analytics logic and enforce tenant isolation at the database layer. Create all three views for every tenant schema.

### 5.1 `sales_by_genre`

```sql
CREATE VIEW store_alpha.sales_by_genre AS
  SELECT g.genre,
         COUNT(oi.item_id)               AS units_sold,
         SUM(oi.unit_price * oi.quantity) AS revenue
  FROM order_items oi
  JOIN games g ON oi.game_id = g.game_id
  GROUP BY g.genre;
```

### 5.2 `top_titles_this_week`

```sql
CREATE VIEW store_alpha.top_titles_this_week AS
  SELECT g.title, g.genre, COUNT(*) AS purchases
  FROM orders o
  JOIN order_items oi ON o.order_id = oi.order_id
  JOIN games g ON oi.game_id = g.game_id
  WHERE o.ordered_at >= NOW() - INTERVAL 7 DAY
  GROUP BY g.title, g.genre
  ORDER BY purchases DESC LIMIT 10;
```

### 5.3 `daily_revenue`

```sql
CREATE VIEW store_alpha.daily_revenue AS
  SELECT DATE(ordered_at) AS sale_date,
         SUM(total_amount) AS revenue
  FROM orders
  GROUP BY DATE(ordered_at)
  ORDER BY sale_date;
```

### 5.4 Quick BI Read-Only User

```sql
-- Create a dedicated read-only user for Quick BI
CREATE USER '{prefix}.quickbi_reader'@'%' IDENTIFIED BY '<strong_password>';

-- Grant SELECT ONLY on views (not raw tables) for each store
GRANT SELECT ON store_alpha.sales_by_genre       TO '{prefix}.quickbi_reader'@'%';
GRANT SELECT ON store_alpha.top_titles_this_week  TO '{prefix}.quickbi_reader'@'%';
GRANT SELECT ON store_alpha.daily_revenue         TO '{prefix}.quickbi_reader'@'%';
-- Repeat for store_beta, store_gamma, store_delta, store_epsilon
```

---

## 6. Application Backend (ECS)

### 6.1 Environment Variables

No hardcoded credentials anywhere in the codebase.

```bash
TIDB_HOST=<tidb-cloud-public-endpoint>
TIDB_PORT=4000
TIDB_USER_STORE_ALPHA={prefix}.user_store_alpha   # one per tenant
TIDB_PASSWORD_STORE_ALPHA=<password>
DASHSCOPE_API_KEY=<qwen-api-key>
```

### 6.2 Required API Endpoints

| Method | Path | Description | Rubric Item |
|---|---|---|---|
| POST | `/api/{store_id}/purchase` | Write order + order_items to correct tenant schema using the tenant's DB user | Write API |
| GET | `/api/{store_id}/recommend/{customer_id}` | Query last 20 purchases → Qwen-Plus → store result → return JSON | AI Quality |
| GET | `/api/{store_id}/health` | Check DB connection. Return 4xx if `store_id` is unknown. | Write API |

### 6.3 Tenant Routing Pattern

```python
TENANTS = {
    'store_alpha':   {'user': '{prefix}.user_store_alpha',   'db': 'store_alpha'},
    'store_beta':    {'user': '{prefix}.user_store_beta',    'db': 'store_beta'},
    'store_gamma':   {'user': '{prefix}.user_store_gamma',   'db': 'store_gamma'},
    'store_delta':   {'user': '{prefix}.user_store_delta',   'db': 'store_delta'},
    'store_epsilon': {'user': '{prefix}.user_store_epsilon', 'db': 'store_epsilon'},
}

def get_connection(store_id: str):
    if store_id not in TENANTS:
        raise HTTPException(status_code=404, detail='Unknown store')
    cfg = TENANTS[store_id]
    return pool.get_connection(user=cfg['user'], database=cfg['db'])
```

### 6.4 Qwen Integration Pattern

Never send raw SQL dumps to Qwen. Always: query TiDB for structured data → format as JSON → send with system prompt → parse JSON response → store in TiDB.

```python
# 1. Query TiDB for last 20 purchases
purchases = db.execute("""
    SELECT g.title, g.genre, oi.unit_price, o.ordered_at
    FROM orders o
    JOIN order_items oi ON o.order_id = oi.order_id
    JOIN games g ON oi.game_id = g.game_id
    WHERE o.customer_id = ? ORDER BY o.ordered_at DESC LIMIT 20
""", [customer_id])

# 2. Format as clean JSON context
context = json.dumps({'customer_id': customer_id, 'purchases': purchases})

# 3. Call Qwen-Plus (OpenAI-compatible SDK)
client = OpenAI(
    api_key=os.environ['DASHSCOPE_API_KEY'],
    base_url='https://dashscope-intl.aliyuncs.com/compatible-mode/v1'
)
response = client.chat.completions.create(
    model='qwen-plus',
    messages=[
        {'role': 'system', 'content': SYSTEM_PROMPT},
        {'role': 'user',   'content': context}
    ]
)

# 4. Parse and store in TiDB
result = json.loads(response.choices[0].message.content)
db.execute(
    "INSERT INTO recommendations (customer_id, game_ids, qwen_reasoning) VALUES (?, ?, ?)",
    [customer_id, json.dumps(result['recommendations']), response.choices[0].message.content]
)
```

### 6.5 Qwen System Prompt

```
You are a video game recommendation engine.
You will receive a customer purchase history as JSON.
Respond ONLY with a JSON object (no other text, no markdown):
{
  "recommendations": [{"title": "...", "genre": "...", "reason": "..."}],
  "summary": "brief overall insight"
}
```

---

## 7. Seed Data Requirements

Each store schema must have enough data to make Qwen's recommendations meaningful. Judges will evaluate recommendation quality against the seeded data.

| Entity | Minimum | Distribution |
|---|---|---|
| `games` | 100+ | All 6 genres: Action, RPG, Strategy, Sports, Indie, Horror. Mix platforms: PC, PS5, Xbox, Switch. |
| `customers` | 50+ | Varied registration dates. At least 20 with recent activity. |
| `orders` | 200+ | Mix of status values. Spread across last 90 days for trend charts. |
| `order_items` | 400+ | Multiple items per order. Varied genres per customer. |

> **Tip:** Design seed data so each customer has clear genre preferences (e.g. customer A buys mostly RPG, customer B buys Action + Indie). This makes Qwen's output demonstrably contextual and improves the AI quality score.

---

## 8. Quick BI Dashboard Setup

Complete these four steps in order before building any charts.

1. **Add Quick BI egress IPs** to TiDB Cloud IP access list (console → Networking → IP Access List). This is the #1 cause of "connection refused" failures.
2. **Create `quickbi_reader` user** in TiDB with GRANT SELECT only on SQL views, not raw tables.
3. **Add TiDB as a data source** in Quick BI. Host = TiDB public endpoint, Port = 4000, User = `quickbi_reader`. Click Test Connection.
4. **Create one Quick BI dataset per view per tenant.** Build three charts from these datasets.

### 8.1 Three Required Charts

| Chart | View | Type | Demo Action |
|---|---|---|---|
| Sales by Genre | `sales_by_genre` | Bar chart: genre vs. revenue | Show per-tenant data; insert in store_beta, confirm store_alpha chart unchanged |
| Top Titles This Week | `top_titles_this_week` | Ranked table / horizontal bar | Refresh after demo purchase; confirm live update |
| Daily Revenue Trend | `daily_revenue` | Line chart: date vs. revenue | Show historical trend, confirm store isolation |

> ⚠️ **Critical:** Judges will insert data into `store_beta` during the demo and verify it does NOT appear on `store_alpha`'s dashboard. If you built datasets on raw tables instead of schema-scoped views, all stores will bleed data and you will fail the isolation test.

---

## 9. Demo Script — 5 Minutes

Rehearse every step. Have all commands pre-typed in a terminal. No recordings — must be live.

| Time | Phase | What to Show |
|---|---|---|
| 0:00–0:30 | Architecture Slide | 1-slide diagram: TiDB schemas, ECS, Qwen, Quick BI. Name the scenario (A — GameVault). Name all 4 TiDB modules. |
| 0:30–1:15 | Isolation + RBAC [M1+M3] | Log in as `user_store_alpha`. `SHOW DATABASES` — only `store_alpha` visible. `SELECT * FROM store_beta.orders` — show ACCESS DENIED. Show TiFlash `AVAILABLE=1`. |
| 1:15–2:00 | Live Write + Qwen AI | `POST /api/store_alpha/purchase`. Then `GET /api/store_alpha/recommend/{customer_id}`. Show the raw Qwen JSON response. Point out contextual reasoning tied to purchase history. |
| 2:00–2:45 | Provisioning [M1] | Run provisioning script live for `store_zeta`. Under 60 seconds. Show new DB, user, views, and TiFlash replicas all created. |
| 2:45–3:15 | Online DDL [M4] | Start write stream to `store_beta`. Run `ALTER TABLE store_alpha.orders ADD COLUMN discount_pct`. Show writes continue. Show new column exists with defaults. |
| 3:15–4:00 | Quick BI + Plan Binding [M2] | Open Quick BI. Show 3 charts. Refresh after live write. Show `store_beta` dashboard has different (isolated) data. Run EXPLAIN showing GLOBAL BINDING active. |
| 4:00–5:00 | Q&A | See prepared answers below. |

### 9.1 Prepared Q&A Answers

**"What happens if a tenant's Resource Group is exhausted?"**
New queries for that tenant are throttled or queued based on the `RU_PER_SEC` limit, while other tenants continue unaffected. One tenant's traffic spike cannot degrade others — that's the key isolation benefit.

**"How does plan binding help at 500 tenants?"**
Without binding, the optimizer generates separate plans per schema. As tenants grow and data distributions diverge, some get efficient plans and others don't — unpredictable performance. GLOBAL BINDING locks the best plan, giving SLA-predictable query times regardless of tenant count.

**"Why qwen-plus over qwen-max?"**
Qwen-plus offers strong reasoning at significantly lower cost per token. For a hackathon with many Qwen calls (one per recommendation request), qwen-max would exhaust the budget faster with marginal quality improvement for structured JSON generation tasks.

**"How would you add a 50th tenant?"**
Run the automated provisioning script with the new tenant name. It creates the database, all 5 tables with AUTO_RANDOM PKs, a scoped DB user, TiFlash replicas, and 3 SQL views in under 60 seconds. No architectural changes. TiDB scales horizontally by adding TiKV nodes — compute and storage scale independently.

---

## 10. 6-Hour Build Timeline

| Hour | Developer 1 (DB/Infra) | Developer 2 (Backend API) | Developer 3 (AI + Analytics) |
|---|---|---|---|
| 1 | Provision TiDB Starter. Create all 5 store schemas, tables, users, RBAC. | Set up ECS: VPC, Security Group, deploy runtime, configure env vars. | Activate Model Studio, get API key, test Qwen-Plus ping from ECS. |
| 2 | Enable TiFlash on all stores (do this early — wait for AVAILABLE=1). Write provisioning script. | Implement `POST /purchase` with tenant routing. Test with curl. | Run seed data script on all 5 stores. Verify genre diversity and order volume. |
| 3 | Write SQL views for all stores. Create `quickbi_reader` with correct grants. | Implement `GET /recommend`. Wire Qwen call, store result in TiDB. | Set up Quick BI: add TiDB data source, build 3 datasets on views. |
| 4 | Implement cross-schema plan binding (M2). Verify GLOBAL BINDING with EXPLAIN. | Test tenant isolation in API (invalid store_id = 4xx). Integration test both endpoints end-to-end. | Build 3 Quick BI charts. Test tenant isolation: store_beta data must not appear in store_alpha dashboard. |
| 5 | Prepare M4 (Online DDL) demo. Write write-loop script. Test ALTER TABLE live. | Polish API: add connection pooling, error handling. Remove any hardcoded credentials. | Verify TiFlash EXPLAIN shows `cop[tiflash]`. Refine Qwen system prompt for clean JSON output. |
| 6 | Full demo dry-run. Time provisioning script (target < 60s). Prepare EXPLAIN screenshots. | Full demo dry-run. Pre-type all curl commands for demo. Verify all endpoints respond. | Full demo dry-run. Rehearse Quick BI refresh flow. Prepare architecture slide. |

---

## 11. Evaluation Rubric Checklist

Use this as a pre-demo checklist. All ⚠️ MANDATORY items must be checked before demo time.

| ✓ | Criterion | Pts | Mandatory | Verification Step |
|---|---|---|---|---|
| ☐ | M1 — 5 tenant schemas created; RBAC cross-tenant ACCESS DENIED | 30 | ⚠️ YES | `SHOW DATABASES` + `SELECT` cross-tenant |
| ☐ | M3 — TiFlash AVAILABLE=1; EXPLAIN shows `cop[tiflash]` | 30 | ⚠️ YES | `information_schema.tiflash_replica` + EXPLAIN |
| ☐ | M2 — GLOBAL BINDING created; reused in EXPLAIN across 2 schemas | 20 | NO | EXPLAIN in `store_alpha` + `store_beta` |
| ☐ | M4 — ADD COLUMN while write stream runs, zero errors | 20 | NO | Live write loop + ALTER TABLE |
| ☐ | Qwen — JSON response stored in TiDB, contextually coherent | 15 | NO | `GET /recommend` endpoint + show DB row |
| ☐ | Quick BI — 3 live charts, tenant isolation test passes | 10 | NO | Insert in `store_beta`, show `store_alpha` unchanged |
| ☐ | Write API — POST routes to correct tenant; invalid ID = 4xx | 10 | NO | curl POST + curl with bad `store_id` |
| ☐ | Code Quality — no hardcoded creds, connection pooling, clean routing | 10 | NO | Code review during demo |

### 11.1 Common Failure Modes to Avoid

- **Quick BI IP not allowlisted** → "Connection refused". Pre-add IPs before the event starts.
- **Qwen returns free text instead of JSON** → Fix: add "Respond ONLY with valid JSON, no markdown" to the system prompt.
- **Quick BI querying raw tables** → All store data bleeds together. Must use schema-scoped views.
- **Using admin user for Quick BI** → Exposes all schemas. Must use `quickbi_reader` with view-only grants.
- **TiFlash not ready** → Enable early (Hour 1–2). Wait for `AVAILABLE=1` before running EXPLAIN.
- **Wrong TiDB username format** → Starter cluster requires cluster prefix. `user_store_alpha` won't work — must be `{prefix}.user_store_alpha`.
- **AUTO_INCREMENT instead of AUTO_RANDOM** → Causes write hotspots under concurrent tenant load. Use AUTO_RANDOM on `orders` and `order_items`.

---

## 12. Stretch Goals (If Time Permits)

### Tier 1: Distributed Fundamentals

- **AUTO_RANDOM comparison**: compare EXPLAIN on tables with AUTO_INCREMENT vs AUTO_RANDOM, show distributed region writes.
- **EXPLAIN ANALYZE**: run on key queries, report RU cost, identify expensive operations, explain per-tenant cost attribution.
- **TiFlash vs TiKV timing**: `SET SESSION tidb_isolation_read_engines='tikv'` and compare execution times against default TiFlash routing.

### Tier 2: Vector Search with Qwen Embeddings

- Generate Qwen embeddings for game descriptions. Store in TiDB `VECTOR` column type.
- Implement semantic search using `VEC_COSINE_DISTANCE` — find games similar to a description.
- Hybrid query: combine vector similarity with SQL filters (e.g. similar to X but `genre='Action'` and `price < 30`).

### Tier 3: TiDB Cloud Branching

- Create a branch for schema migration testing before applying DDL to production.
- Mass tenant provisioning: extend the script to create 20 tenants, benchmark total provisioning time.