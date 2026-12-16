# Module 3 Database Design

Additive SQLAlchemy tables in `opencrewbot_m1.db`:
- `memory_records` (ID, title, content, memory_type, category, visibility_scope, owner_agent_id, execution_id, confidence, verification_status, version, is_archived, expires_at, created_at, updated_at)
- `memory_versions` (version history per `memory_id`)
- `memory_sources` (provenance & evidence links)
- `memory_embeddings` (vector JSON + model/adapter metadata)
- `memory_reviews` (pending/approved/rejected governance queue)
- `memory_conflicts` (preserved conflicting records + resolution status)
- `memory_access_logs` (audit trail of retrievals and denied access)
- `memory_ingestion_jobs` (idempotent ingestion tracking)
- `knowledge_entities` (ID, entity_type, name, description, metadata_json)
- `knowledge_relationships` (source_entity_id, relationship_type, target_entity_id, evidence_ref, confidence)
