-- Extraction (task 07).

-- Model that read the post. NULL = no AI was used (photo without text).
ALTER TABLE offers ADD COLUMN extractor text;

-- Every model call and its cost, for the spending limit. raw_post_id has no
-- foreign key on purpose: the money stays spent after the post is deleted.
CREATE TABLE llm_usage (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    called_at timestamptz NOT NULL DEFAULT now(),
    model text NOT NULL,
    raw_post_id bigint,
    input_tokens integer NOT NULL CHECK (input_tokens >= 0),
    output_tokens integer NOT NULL CHECK (output_tokens >= 0),
    cost_usd numeric(14, 8) NOT NULL CHECK (cost_usd >= 0),
    -- false: the worst case is counted because no answer told the real cost.
    settled boolean NOT NULL DEFAULT false
);

-- A withdrawn agreement also erases what a model read in the channel's posts.
-- The posts go back to the queue.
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
    UPDATE offers SET text_emb = NULL WHERE channel_id = NEW.id;
    UPDATE raw_posts SET status = 'pending', processed_at = NULL, last_error = NULL
        WHERE channel_id = NEW.id AND id IN (
            SELECT raw_post_id FROM offers
            WHERE channel_id = NEW.id AND extractor IS NOT NULL
        );
    DELETE FROM offers WHERE channel_id = NEW.id AND extractor IS NOT NULL;
    RETURN NULL;
END;
$$;
