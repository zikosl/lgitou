-- What the minimum quantity counts: "100 pieces" and "2 cartons" are not the
-- same offer (backlog B8). NULL: the post does not say.
ALTER TABLE offers
    ADD COLUMN min_qty_unit text
        CHECK (min_qty_unit IN
            ('piece', 'dozen', 'carton', 'pack', 'kg', 'meter', 'other'));
