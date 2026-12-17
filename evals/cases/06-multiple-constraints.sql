SET lock_timeout = '2s';
ALTER TABLE shipments
  ADD CONSTRAINT shipments_weight_positive CHECK (weight_grams > 0) NOT VALID,
  ADD CONSTRAINT shipments_order_fk FOREIGN KEY (order_id) REFERENCES orders (id);
