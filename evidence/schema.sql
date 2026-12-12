-- Schema created by DatabaseManager.create_tables()
-- Foreign keys are enforced with PRAGMA foreign_keys = ON; on every connection.

CREATE TABLE IF NOT EXISTS members (
            member_number INTEGER NOT NULL,
            PRIMARY KEY (member_number)
        );

CREATE TABLE IF NOT EXISTS items (
            item_id INTEGER NOT NULL,
            item_name TEXT NOT NULL UNIQUE,
            PRIMARY KEY (item_id AUTOINCREMENT)
        );

CREATE TABLE IF NOT EXISTS transactions (
            transaction_id INTEGER NOT NULL,
            basket_code TEXT NOT NULL UNIQUE,
            member_number INTEGER NOT NULL,
            transaction_date TEXT NOT NULL,
            PRIMARY KEY (transaction_id AUTOINCREMENT),
            FOREIGN KEY (member_number) REFERENCES members (member_number)
        );

CREATE TABLE IF NOT EXISTS basket_items (
            basket_item_id INTEGER NOT NULL,
            transaction_id INTEGER NOT NULL,
            item_id INTEGER NOT NULL,
            quantity INTEGER NOT NULL,
            PRIMARY KEY (basket_item_id AUTOINCREMENT),
            FOREIGN KEY (transaction_id) REFERENCES transactions (transaction_id),
            FOREIGN KEY (item_id) REFERENCES items (item_id),
            UNIQUE (transaction_id, item_id)
        );

CREATE INDEX IF NOT EXISTS idx_transactions_member ON transactions (member_number);

CREATE INDEX IF NOT EXISTS idx_transactions_date ON transactions (transaction_date);

CREATE INDEX IF NOT EXISTS idx_basket_items_item ON basket_items (item_id);

CREATE UNIQUE INDEX IF NOT EXISTS idx_transactions_member_date ON transactions (member_number, transaction_date);
