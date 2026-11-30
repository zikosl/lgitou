-- Written agreement of the channel owner before any AI step on their posts or
-- photos (docs/decisions/0005). NULL = never given, or withdrawn.
ALTER TABLE channels
    ADD COLUMN ai_consent_at timestamptz,
    -- Where the signed agreement is filed. Never the document, never a contact.
    ADD COLUMN ai_consent_ref text,
    ADD CONSTRAINT channels_ai_consent_has_ref
        CHECK (ai_consent_at IS NULL OR coalesce(length(trim(ai_consent_ref)), 0) > 0);

-- A withdrawn agreement, or a removed channel, erases what was computed from the
-- channel. A product centroid mixes several channels: it is emptied and computed
-- again later.
CREATE FUNCTION erase_derived_data_without_consent() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    UPDATE offer_images SET clip_emb = NULL, phash = NULL
        WHERE raw_post_id IN (SELECT id FROM raw_posts WHERE channel_id = NEW.id);
    UPDATE products SET centroid = NULL, updated_at = now()
        WHERE id IN (
            SELECT product_id FROM offers
            WHERE channel_id = NEW.id AND product_id IS NOT NULL
        );
    UPDATE offers SET text_emb = NULL WHERE channel_id = NEW.id;
    RETURN NULL;
END;
$$;

CREATE TRIGGER channels_consent_withdrawn
    AFTER UPDATE OF ai_consent_at, status ON channels
    FOR EACH ROW
    WHEN (
        (OLD.ai_consent_at IS NOT NULL AND NEW.ai_consent_at IS NULL)
        OR (OLD.status <> 'removed' AND NEW.status = 'removed')
    )
    EXECUTE FUNCTION erase_derived_data_without_consent();
