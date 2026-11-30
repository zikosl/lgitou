-- A removed channel is a withdrawal of the whole channel: its offers read
-- without a model (photos only) were left 'active' and came back if the channel
-- was shown again. A product also kept the title taken from the leaving channel.
CREATE OR REPLACE FUNCTION erase_derived_data_without_consent() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    UPDATE offer_images SET clip_emb = NULL, phash = NULL
        WHERE raw_post_id IN (SELECT id FROM raw_posts WHERE channel_id = NEW.id);
    UPDATE products p SET centroid = NULL, updated_at = now(),
        title = (
            SELECT o.title FROM offers o
            WHERE o.product_id = p.id AND o.channel_id <> NEW.id
                AND o.title IS NOT NULL
            ORDER BY o.posted_at, o.id LIMIT 1
        )
        WHERE p.id IN (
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
    IF NEW.status = 'removed' THEN
        UPDATE offers SET status = 'removed', updated_at = now()
            WHERE channel_id = NEW.id AND status <> 'removed';
    END IF;
    RETURN NULL;
END;
$$;
