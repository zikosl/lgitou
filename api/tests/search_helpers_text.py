"""Catalog rows for the name search tests. No image library needed."""


class TextShop:
    def __init__(self, conn):
        self.conn = conn
        self.messages = 0
        self.channels = 0

    def channel(self) -> int:
        self.channels += 1
        return self.conn.execute(
            "INSERT INTO channels (username, status) VALUES (%s, 'active') RETURNING id",
            (f"canal_test_{self.channels}",),
        ).fetchone()[0]

    def add(
        self, title, *, channel=None, days_old=1, price=None, category=None,
        wilaya=None, product=None, status="active",
    ) -> int:
        channel = channel or self.channel()
        self.messages += 1
        post = self.conn.execute(
            "INSERT INTO raw_posts (channel_id, tg_message_id, posted_at, content_hash) "
            "VALUES (%s, %s, now() - make_interval(secs => %s), %s) RETURNING id",
            (channel, self.messages, days_old * 86_400, "0" * 64),
        ).fetchone()[0]
        return self.conn.execute(
            "INSERT INTO offers (raw_post_id, channel_id, title, status, price_dzd, "
            "category_id, wilaya_code, product_id, posted_at) "
            "SELECT id, channel_id, %s, %s, %s, "
            "(SELECT id FROM categories WHERE slug = %s), %s, %s, posted_at "
            "FROM raw_posts WHERE id = %s RETURNING id",
            (title, status, price, category, wilaya, product, post),
        ).fetchone()[0]
