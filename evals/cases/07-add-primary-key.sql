SET lock_timeout = '2s';
ALTER TABLE order_items ADD CONSTRAINT order_items_pk PRIMARY KEY (order_id, item_id);
