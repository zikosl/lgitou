-- Saved offers (docs/decisions/0009, P6): a reference, the title and the link of
-- the post. No contact, price or photo is copied: they are read from the offer
-- while it lives.

CREATE TABLE saved_offers (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id bigint NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    -- Emptied when the offer is deleted (60 days, or a new reading of the post).
    offer_id bigint REFERENCES offers (id) ON DELETE SET NULL,
    channel_id integer NOT NULL REFERENCES channels (id) ON DELETE CASCADE,
    -- The post: finds the offer again after a new reading.
    tg_message_id bigint NOT NULL CHECK (tg_message_id > 0),
    title text CHECK (char_length(title) <= 200),
    post_url text NOT NULL,
    saved_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (user_id, offer_id)
);

CREATE INDEX saved_offers_user_idx ON saved_offers (user_id, saved_at DESC);
CREATE INDEX saved_offers_offer_idx ON saved_offers (offer_id);
CREATE INDEX saved_offers_channel_idx ON saved_offers (channel_id);

-- A removed channel is a withdrawal: nothing of it stays in anyone's list.
CREATE FUNCTION erase_saved_of_removed_channel() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    DELETE FROM saved_offers WHERE channel_id = NEW.id;
    RETURN NULL;
END;
$$;

CREATE TRIGGER channels_erase_saved
    AFTER UPDATE OF status ON channels
    FOR EACH ROW WHEN (NEW.status = 'removed')
    EXECUTE FUNCTION erase_saved_of_removed_channel();
