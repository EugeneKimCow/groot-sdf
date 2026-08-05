CREATE EXTENSION IF NOT EXISTS vector;

CREATE SCHEMA IF NOT EXISTS groot_projection;

CREATE TABLE IF NOT EXISTS groot_projection.document_vector_projection (
  projection_version text PRIMARY KEY,
  projection_fingerprint char(64) NOT NULL
    CHECK (projection_fingerprint ~ '^[0-9a-f]{64}$'),
  source_manifest_sha256 char(64) NOT NULL
    CHECK (source_manifest_sha256 ~ '^[0-9a-f]{64}$'),
  dimensions integer NOT NULL CHECK (dimensions = 16),
  vocabulary jsonb NOT NULL
);

CREATE TABLE IF NOT EXISTS groot_projection.document_vector (
  projection_version text NOT NULL
    REFERENCES groot_projection.document_vector_projection(projection_version)
    ON DELETE CASCADE,
  document_id text NOT NULL,
  locator text NOT NULL,
  source_sha256 char(64) NOT NULL CHECK (source_sha256 ~ '^[0-9a-f]{64}$'),
  embedding vector(16) NOT NULL,
  PRIMARY KEY (projection_version, document_id),
  CHECK (vector_dims(embedding) = 16)
);

CREATE INDEX IF NOT EXISTS document_vector_embedding_hnsw
  ON groot_projection.document_vector
  USING hnsw (embedding vector_cosine_ops);
