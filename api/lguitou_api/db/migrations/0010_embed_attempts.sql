-- A photo that cannot be read is tried three times by the indexer, then left.
ALTER TABLE offer_images
    ADD COLUMN embed_attempts smallint NOT NULL DEFAULT 0
        CHECK (embed_attempts >= 0);

-- Another file behind the same row starts again from zero.
CREATE FUNCTION reset_embed_attempts() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    NEW.embed_attempts := 0;
    RETURN NEW;
END;
$$;

CREATE TRIGGER offer_images_new_file
    BEFORE UPDATE OF content_sha256, storage_key ON offer_images
    FOR EACH ROW
    WHEN (
        OLD.content_sha256 IS DISTINCT FROM NEW.content_sha256
        OR OLD.storage_key IS DISTINCT FROM NEW.storage_key
    )
    EXECUTE FUNCTION reset_embed_attempts();
