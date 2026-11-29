-- Collector state: unfinished first read of a channel, failed photo downloads.

-- NULL: nothing left to read backwards. Otherwise the first read stopped here:
-- messages with a lower id, inside the age window, are still to be read.
ALTER TABLE channels
    ADD COLUMN backfill_before bigint CHECK (backfill_before > 0);

-- Failed downloads in a row of the photo this row waits for, 0 after a success.
-- The collector stops trying at its own limit.
ALTER TABLE offer_images
    ADD COLUMN download_attempts smallint NOT NULL DEFAULT 0
        CHECK (download_attempts >= 0);

-- A photo missing before this column existed has failed once.
UPDATE offer_images SET download_attempts = 1 WHERE storage_key IS NULL;
