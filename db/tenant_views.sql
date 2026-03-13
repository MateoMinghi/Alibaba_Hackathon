-- Template for tenant views
-- Placeholders: {db_name}

CREATE OR REPLACE VIEW {db_name}.sales_by_genre AS
  SELECT g.genre,
         COUNT(oi.item_id)               AS units_sold,
         SUM(oi.unit_price * oi.quantity) AS revenue
  FROM {db_name}.order_items oi
  JOIN {db_name}.games g ON oi.game_id = g.game_id
  GROUP BY g.genre;

CREATE OR REPLACE VIEW {db_name}.top_titles_this_week AS
  SELECT g.title, g.genre, COUNT(*) AS purchases
  FROM {db_name}.orders o
  JOIN {db_name}.order_items oi ON o.order_id = oi.order_id
  JOIN {db_name}.games g ON oi.game_id = g.game_id
  WHERE o.ordered_at >= NOW() - INTERVAL 7 DAY
  GROUP BY g.title, g.genre
  ORDER BY purchases DESC LIMIT 10;

CREATE OR REPLACE VIEW {db_name}.daily_revenue AS
  SELECT DATE(ordered_at) AS sale_date,
         SUM(total_amount) AS revenue
  FROM {db_name}.orders
  GROUP BY DATE(ordered_at)
  ORDER BY sale_date;
