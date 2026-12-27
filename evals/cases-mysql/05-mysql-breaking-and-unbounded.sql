ALTER TABLE orders DROP COLUMN legacy_code, ALGORITHM=INSTANT;
UPDATE orders SET archived = 1;
