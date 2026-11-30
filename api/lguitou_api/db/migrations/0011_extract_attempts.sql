-- Server or network failures met while a model read the post. One retry, then
-- the post is marked failed so that it cannot block the queue.
ALTER TABLE raw_posts
    ADD COLUMN extract_attempts smallint NOT NULL DEFAULT 0
        CHECK (extract_attempts >= 0);

-- An edited post starts again from zero.
CREATE FUNCTION reset_extract_attempts() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    NEW.extract_attempts := 0;
    RETURN NEW;
END;
$$;

CREATE TRIGGER raw_posts_new_content
    BEFORE UPDATE OF content_hash ON raw_posts
    FOR EACH ROW
    WHEN (OLD.content_hash IS DISTINCT FROM NEW.content_hash)
    EXECUTE FUNCTION reset_extract_attempts();
