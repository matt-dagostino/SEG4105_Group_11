-- SmartRoute Phase 2 ETL schema (SQLite)
-- One inquiry is the unit of work. FAQ resolution produces no dispatch row.

PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS faq (
    faq_id TEXT PRIMARY KEY NOT NULL,
    answer TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS inquiry (
    inquiry_id TEXT PRIMARY KEY NOT NULL,
    intent TEXT NOT NULL CHECK (intent IN ('support', 'sales', 'review')),
    faq_id TEXT NULL REFERENCES faq(faq_id),
    CHECK (
        (faq_id IS NULL)
        OR (intent = 'support' AND faq_id IS NOT NULL)
    )
);

CREATE TABLE IF NOT EXISTS dispatch (
    inquiry_id TEXT PRIMARY KEY NOT NULL REFERENCES inquiry(inquiry_id),
    destination TEXT NOT NULL CHECK (
        destination IN ('crm', 'helpdesk', 'review_queue')
    )
);
