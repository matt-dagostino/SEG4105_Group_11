-- FAQ titles + support-case metadata for demo answer-or-case flow.

ALTER TABLE faq ADD COLUMN title TEXT NOT NULL DEFAULT '';

ALTER TABLE case_state ADD COLUMN routing_reason TEXT;
ALTER TABLE case_state ADD COLUMN question_fingerprint TEXT;

CREATE TABLE IF NOT EXISTS case_counter (
    name TEXT PRIMARY KEY NOT NULL,
    next_value INTEGER NOT NULL
);

INSERT OR IGNORE INTO case_counter(name, next_value) VALUES ('support', 1042);
