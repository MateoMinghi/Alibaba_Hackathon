-- Template for a tenant schema
-- Placeholders: {db_name}

CREATE TABLE IF NOT EXISTS {db_name}.games (
  game_id      BIGINT       AUTO_RANDOM PRIMARY KEY,
  title        VARCHAR(255) NOT NULL,
  genre        ENUM('Action','RPG','Strategy','Sports','Indie','Horror') NOT NULL,
  platform     VARCHAR(100),
  price        DECIMAL(10,2) NOT NULL,
  release_date DATE,
  stock        INT DEFAULT 0
);

CREATE TABLE IF NOT EXISTS {db_name}.customers (
  customer_id   BIGINT       AUTO_RANDOM PRIMARY KEY,
  name          VARCHAR(255) NOT NULL,
  email         VARCHAR(255) UNIQUE NOT NULL,
  registered_at DATETIME DEFAULT NOW(),
  last_active   DATETIME
);

CREATE TABLE IF NOT EXISTS {db_name}.orders (
  order_id     BIGINT        AUTO_RANDOM PRIMARY KEY,
  customer_id  BIGINT        NOT NULL,
  total_amount DECIMAL(10,2) NOT NULL,
  status       ENUM('pending','completed','cancelled','refunded') DEFAULT 'pending',
  ordered_at   DATETIME      DEFAULT NOW(),
  INDEX idx_customer  (customer_id),
  INDEX idx_ordered_at (ordered_at)
);

CREATE TABLE IF NOT EXISTS {db_name}.order_items (
  item_id    BIGINT        AUTO_RANDOM PRIMARY KEY,
  order_id   BIGINT        NOT NULL,
  game_id    BIGINT        NOT NULL,
  quantity   INT           NOT NULL DEFAULT 1,
  unit_price DECIMAL(10,2) NOT NULL,
  INDEX idx_order (order_id),
  INDEX idx_game  (game_id)
);

CREATE TABLE IF NOT EXISTS {db_name}.recommendations (
  rec_id         BIGINT   AUTO_RANDOM PRIMARY KEY,
  customer_id    BIGINT   NOT NULL,
  game_ids       JSON,
  qwen_reasoning TEXT,
  generated_at   DATETIME DEFAULT NOW(),
  INDEX idx_customer (customer_id)
);
