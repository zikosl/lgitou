-- Product groups are computed from photo vectors: a withdrawn agreement (or a
-- removed channel) also takes the channel's offers out of their groups.
CREATE OR REPLACE FUNCTION erase_derived_data_without_consent() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    UPDATE offer_images SET clip_emb = NULL, phash = NULL
        WHERE raw_post_id IN (SELECT id FROM raw_posts WHERE channel_id = NEW.id);
    UPDATE products SET centroid = NULL, updated_at = now()
        WHERE id IN (
            SELECT product_id FROM offers
            WHERE channel_id = NEW.id AND product_id IS NOT NULL
        );
    UPDATE offers SET text_emb = NULL, product_id = NULL WHERE channel_id = NEW.id;
    UPDATE raw_posts SET status = 'pending', processed_at = NULL, last_error = NULL
        WHERE channel_id = NEW.id AND id IN (
            SELECT raw_post_id FROM offers
            WHERE channel_id = NEW.id AND extractor IS NOT NULL
        );
    DELETE FROM offers WHERE channel_id = NEW.id AND extractor IS NOT NULL;
    RETURN NULL;
END;
$$;
