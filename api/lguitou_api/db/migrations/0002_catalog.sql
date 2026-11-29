-- Catalog: public channels, their posts, extracted offers, images, products.
-- wilaya_code is the official wilaya number. The range is deliberately wide so
-- that an administrative change needs no migration.

CREATE TABLE categories (
    id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    slug text NOT NULL UNIQUE CHECK (slug ~ '^[a-z]+(-[a-z]+)*$'),
    name_ar text NOT NULL,
    name_fr text NOT NULL
);

CREATE TABLE wholesalers (
    id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    display_name text NOT NULL,
    wilaya_code smallint CHECK (wilaya_code BETWEEN 1 AND 99),
    -- Only what the wholesaler published.
    published_phone text,
    verified boolean NOT NULL DEFAULT false,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE channels (
    id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    -- Public username in lower case, as in https://t.me/s/<username>.
    -- The format excludes private invite links.
    username text NOT NULL UNIQUE CHECK (username ~ '^[a-z][a-z0-9_]{3,31}$'),
    title text,
    wholesaler_id integer REFERENCES wholesalers (id) ON DELETE SET NULL,
    category_id integer REFERENCES categories (id) ON DELETE SET NULL,
    wilaya_code smallint CHECK (wilaya_code BETWEEN 1 AND 99),
    -- 'removed' = the wholesaler asked us to take the channel out.
    status text NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending', 'active', 'paused', 'removed')),
    -- Resume point. Write it with GREATEST(last_message_id, new value).
    last_message_id bigint NOT NULL DEFAULT 0 CHECK (last_message_id >= 0),
    last_polled_at timestamptz,
    error_count integer NOT NULL DEFAULT 0 CHECK (error_count >= 0),
    last_error text,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE raw_posts (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    channel_id integer NOT NULL REFERENCES channels (id) ON DELETE CASCADE,
    -- For an album: the lowest message id of the group, whatever the source.
    tg_message_id bigint NOT NULL CHECK (tg_message_id > 0),
    -- Empty for a single message. For an album: every message id of the group.
    album_message_ids bigint[] NOT NULL DEFAULT '{}',
    body text,
    posted_at timestamptz NOT NULL,
    is_edited boolean NOT NULL DEFAULT false,
    -- SHA-256 (hex) of the stable content: text, message ids, photo count.
    -- Never include CDN URLs or view counts: they change between two reads.
    content_hash text NOT NULL CHECK (content_hash ~ '^[0-9a-f]{64}$'),
    fetched_at timestamptz NOT NULL DEFAULT now(),
    -- An edited post goes back to 'pending'. The worker marks it done with
    -- "WHERE id = ... AND content_hash = ..." so a concurrent edit is not lost.
    status text NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending', 'processed', 'skipped', 'failed')),
    processed_at timestamptz,
    last_error text,
    UNIQUE (channel_id, tg_message_id),
    UNIQUE (id, channel_id),
    CHECK (
        cardinality(album_message_ids) = 0
        OR (
            tg_message_id = ANY (album_message_ids)
            AND tg_message_id <= ALL (album_message_ids)
        )
    )
);

CREATE INDEX raw_posts_pending_idx ON raw_posts (fetched_at)
    WHERE status = 'pending';

CREATE FUNCTION reject_posts_of_removed_channel() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM channels WHERE id = NEW.channel_id AND status = 'removed'
    ) THEN
        RAISE EXCEPTION 'channel % was removed and must not be collected', NEW.channel_id
            USING ERRCODE = 'integrity_constraint_violation';
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER raw_posts_reject_removed_channel
    BEFORE INSERT ON raw_posts
    FOR EACH ROW EXECUTE FUNCTION reject_posts_of_removed_channel();

CREATE TABLE products (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    category_id integer REFERENCES categories (id) ON DELETE SET NULL,
    title text,
    centroid vector(512),
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX products_centroid_idx ON products
    USING hnsw (centroid vector_cosine_ops);

CREATE TABLE offers (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    raw_post_id bigint NOT NULL,
    channel_id integer NOT NULL,
    -- 0 for the first offer of a post. Reprocessing upserts on (raw_post_id, item_no).
    item_no smallint NOT NULL DEFAULT 0 CHECK (item_no >= 0),
    product_id bigint REFERENCES products (id) ON DELETE SET NULL,
    category_id integer REFERENCES categories (id) ON DELETE SET NULL,
    title text,
    -- Both are computed by the application (docs/search.md, steps 1 and 2).
    title_norm text,
    phonetic_key text,
    -- NULL = price not published ("السعر في الخاص"). Never 0.
    price_dzd numeric(12, 2) CHECK (price_dzd > 0),
    price_unit text
        CHECK (price_unit IN ('piece', 'dozen', 'carton', 'pack', 'kg', 'meter', 'other')),
    -- Pieces in one priced unit, only when the post says it.
    units_per_price integer CHECK (units_per_price > 0),
    min_qty integer CHECK (min_qty > 0),
    variants jsonb NOT NULL DEFAULT '{}'::jsonb,
    wilaya_code smallint CHECK (wilaya_code BETWEEN 1 AND 99),
    -- Contact exactly as the wholesaler published it.
    contact_phone text,
    contact_handle text,
    status text NOT NULL DEFAULT 'active'
        CHECK (status IN ('active', 'expired', 'hidden', 'removed')),
    posted_at timestamptz NOT NULL,
    expires_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    search_tsv tsvector GENERATED ALWAYS AS (
        to_tsvector('simple'::regconfig, coalesce(title_norm, ''))
    ) STORED,
    text_emb vector(1024),
    UNIQUE (raw_post_id, item_no),
    UNIQUE (id, raw_post_id),
    CHECK (expires_at > posted_at),
    FOREIGN KEY (raw_post_id, channel_id)
        REFERENCES raw_posts (id, channel_id) ON DELETE CASCADE
);

CREATE INDEX offers_status_posted_idx ON offers (status, posted_at DESC);
CREATE INDEX offers_channel_posted_idx ON offers (channel_id, posted_at DESC);
CREATE INDEX offers_product_idx ON offers (product_id);
CREATE INDEX offers_search_tsv_idx ON offers USING gin (search_tsv);
CREATE INDEX offers_title_norm_trgm_idx ON offers USING gin (title_norm gin_trgm_ops);
CREATE INDEX offers_phonetic_trgm_idx ON offers USING gin (phonetic_key gin_trgm_ops);
CREATE INDEX offers_text_emb_idx ON offers USING hnsw (text_emb vector_cosine_ops);

-- Photos of wholesalers' posts only. Search photos are never stored.
-- The collector creates the row; offer_id, phash and clip_emb come later.
CREATE TABLE offer_images (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    raw_post_id bigint NOT NULL REFERENCES raw_posts (id) ON DELETE CASCADE,
    offer_id bigint,
    -- 0-based order of the photo inside the post.
    image_no smallint NOT NULL CHECK (image_no >= 0),
    -- The message that carries this photo (differs from the post key in albums).
    tg_message_id bigint NOT NULL CHECK (tg_message_id > 0),
    -- Telegram CDN address. It expires: download it soon after reading the page.
    source_url text,
    storage_key text,
    content_sha256 text CHECK (content_sha256 ~ '^[0-9a-f]{64}$'),
    width integer CHECK (width > 0),
    height integer CHECK (height > 0),
    phash bit(64),
    clip_emb vector(512),
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (raw_post_id, image_no),
    -- An image can only belong to an offer of the same post.
    FOREIGN KEY (offer_id, raw_post_id)
        REFERENCES offers (id, raw_post_id) ON DELETE SET NULL (offer_id)
);

CREATE INDEX offer_images_offer_idx ON offer_images (offer_id);
CREATE INDEX offer_images_phash_idx ON offer_images (phash);
CREATE INDEX offer_images_clip_emb_idx ON offer_images
    USING hnsw (clip_emb vector_cosine_ops);

-- Terms sharing a group_no mean the same thing.
CREATE TABLE synonyms (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    group_no integer NOT NULL,
    term text NOT NULL,
    term_norm text NOT NULL,
    UNIQUE (group_no, term_norm)
);

CREATE INDEX synonyms_term_norm_idx ON synonyms (term_norm);
