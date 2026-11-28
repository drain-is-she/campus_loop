-- statement
CREATE EXTENSION IF NOT EXISTS vector;
-- statement
ALTER TABLE document_embeddings ADD COLUMN IF NOT EXISTS embedding vector(384);
-- statement
CREATE INDEX IF NOT EXISTS ix_document_embeddings_hnsw ON document_embeddings USING hnsw (embedding vector_cosine_ops);
-- statement
CREATE INDEX IF NOT EXISTS ix_document_pages_fts ON document_pages USING gin (to_tsvector('english', text));
-- statement
CREATE INDEX IF NOT EXISTS ix_items_name_fts ON items USING gin (to_tsvector('english', name || ' ' || description));
-- statement
CREATE OR REPLACE VIEW lost_items AS SELECT id, owner_id, name, category, description, color, brand, location, event_at, status, created_at FROM lost_found WHERE kind='lost';
-- statement
CREATE OR REPLACE VIEW found_items AS SELECT id, owner_id, name, category, description, color, brand, location, event_at, handover_location, with_security, status, created_at FROM lost_found WHERE kind='found';
-- statement
ALTER TABLE items ENABLE ROW LEVEL SECURITY;
-- statement
DROP POLICY IF EXISTS items_select ON items;
-- statement
CREATE POLICY items_select ON items FOR SELECT USING (status <> 'removed');
-- statement
DROP POLICY IF EXISTS items_owner_write ON items;
-- statement
CREATE POLICY items_owner_write ON items FOR ALL USING (owner_id = nullif(current_setting('app.user_id', true),'')::bigint) WITH CHECK (owner_id = nullif(current_setting('app.user_id', true),'')::bigint);
-- statement
ALTER TABLE item_requests ENABLE ROW LEVEL SECURITY;
-- statement
DROP POLICY IF EXISTS item_requests_self ON item_requests;
-- statement
CREATE POLICY item_requests_self ON item_requests FOR ALL USING (requester_id = nullif(current_setting('app.user_id', true),'')::bigint) WITH CHECK (requester_id = nullif(current_setting('app.user_id', true),'')::bigint);
-- statement
ALTER TABLE messages ENABLE ROW LEVEL SECURITY;
-- statement
DROP POLICY IF EXISTS messages_participants ON messages;
-- statement
CREATE POLICY messages_participants ON messages FOR ALL USING (EXISTS (SELECT 1 FROM conversations c WHERE c.id=conversation_id AND nullif(current_setting('app.user_id', true),'')::bigint IN (c.user_a_id,c.user_b_id))) WITH CHECK (EXISTS (SELECT 1 FROM conversations c WHERE c.id=conversation_id AND nullif(current_setting('app.user_id', true),'')::bigint IN (c.user_a_id,c.user_b_id)));
-- statement
ALTER TABLE notifications ENABLE ROW LEVEL SECURITY;
-- statement
DROP POLICY IF EXISTS notifications_self ON notifications;
-- statement
CREATE POLICY notifications_self ON notifications FOR ALL USING (user_id = nullif(current_setting('app.user_id', true),'')::bigint) WITH CHECK (user_id = nullif(current_setting('app.user_id', true),'')::bigint);
-- statement
ALTER TABLE user_profiles ENABLE ROW LEVEL SECURITY;
-- statement
DROP POLICY IF EXISTS profiles_self_select ON user_profiles;
-- statement
CREATE POLICY profiles_self_select ON user_profiles FOR SELECT USING (user_id = nullif(current_setting('app.user_id', true),'')::bigint);
-- statement
DROP POLICY IF EXISTS profiles_self_update ON user_profiles;
-- statement
CREATE POLICY profiles_self_update ON user_profiles FOR UPDATE USING (user_id = nullif(current_setting('app.user_id', true),'')::bigint) WITH CHECK (user_id = nullif(current_setting('app.user_id', true),'')::bigint);
