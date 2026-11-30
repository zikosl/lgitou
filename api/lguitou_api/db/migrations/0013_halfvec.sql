-- Embeddings in half precision (pgvector 0.7 and later): half the size in the
-- table and in the HNSW indexes. Cosine similarities move by about 0.001 at
-- most, far below the steps between the result tiers.
DROP INDEX products_centroid_idx;
DROP INDEX offers_text_emb_idx;
DROP INDEX offer_images_clip_emb_idx;

ALTER TABLE products ALTER COLUMN centroid TYPE halfvec(512);
ALTER TABLE offers ALTER COLUMN text_emb TYPE halfvec(1024);
ALTER TABLE offer_images ALTER COLUMN clip_emb TYPE halfvec(512);

CREATE INDEX products_centroid_idx ON products
    USING hnsw (centroid halfvec_cosine_ops);
CREATE INDEX offers_text_emb_idx ON offers USING hnsw (text_emb halfvec_cosine_ops);
CREATE INDEX offer_images_clip_emb_idx ON offer_images
    USING hnsw (clip_emb halfvec_cosine_ops);
