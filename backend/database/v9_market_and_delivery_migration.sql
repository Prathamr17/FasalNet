BEGIN;

CREATE TABLE IF NOT EXISTS mh_market_prices (
  id            SERIAL PRIMARY KEY,
  arrival_date  DATE NOT NULL,
  state         VARCHAR(100) DEFAULT 'Maharashtra',
  district      VARCHAR(100),
  market        VARCHAR(150) NOT NULL,
  commodity     VARCHAR(100) NOT NULL,
  variety       VARCHAR(100) DEFAULT 'Local',
  grade         VARCHAR(50) DEFAULT 'FAQ',
  min_price     NUMERIC(10,2),
  max_price     NUMERIC(10,2),
  modal_price   NUMERIC(10,2) NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_mh_market_lookup
  ON mh_market_prices(market, commodity, arrival_date);

-- Preserve delivery history when its assigned user is removed.
ALTER TABLE deliveries ALTER COLUMN delivery_boy_id DROP NOT NULL;

-- Ensure products table supports emoji icon column expected by product endpoints.
ALTER TABLE products ADD COLUMN IF NOT EXISTS image_emoji VARCHAR(10) DEFAULT '🌾';

COMMIT;
