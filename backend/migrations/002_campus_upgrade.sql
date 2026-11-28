-- Additive indexes for student search subscriptions and claim timelines.
-- Columns and tables are created portably by app.migrate before this script runs.
-- statement
CREATE INDEX IF NOT EXISTS ix_search_subscriptions_query_active ON search_subscriptions (lower(query), active);
-- statement
CREATE INDEX IF NOT EXISTS ix_claim_events_claim_time ON claim_events (claim_id, created_at);
-- statement
CREATE INDEX IF NOT EXISTS ix_campus_locations_active ON campus_locations (active, name);
