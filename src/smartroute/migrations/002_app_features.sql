-- Application features: multi-turn cases, receipts, overrides.
-- Applied once via schema_migrations (see db.migrate).

ALTER TABLE faq ADD COLUMN phrase TEXT NOT NULL DEFAULT '';

CREATE TABLE IF NOT EXISTS case_state (
    inquiry_id TEXT PRIMARY KEY NOT NULL REFERENCES inquiry(inquiry_id),
    status TEXT NOT NULL CHECK (
        status IN (
            'open',
            'answered',
            'qualifying',
            'routed',
            'review',
            'taken_over'
        )
    ),
    provider_mode TEXT NOT NULL DEFAULT 'mock',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS case_turn (
    turn_id INTEGER PRIMARY KEY AUTOINCREMENT,
    inquiry_id TEXT NOT NULL REFERENCES inquiry(inquiry_id),
    role TEXT NOT NULL CHECK (role IN ('customer', 'assistant', 'system', 'admin')),
    body_redacted TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS lead_profile (
    inquiry_id TEXT PRIMARY KEY NOT NULL REFERENCES inquiry(inquiry_id),
    budget INTEGER,
    company_size INTEGER,
    urgency TEXT,
    -- Stored for CRM handoff only; never written to ordinary logs/analytics views.
    contact TEXT
);

CREATE TABLE IF NOT EXISTS dispatch_receipt (
    receipt_id INTEGER PRIMARY KEY AUTOINCREMENT,
    inquiry_id TEXT NOT NULL REFERENCES inquiry(inquiry_id),
    destination TEXT NOT NULL CHECK (
        destination IN ('crm', 'helpdesk', 'review_queue')
    ),
    remote_id TEXT,
    status TEXT NOT NULL CHECK (status IN ('acknowledged', 'failed', 'pending')),
    attempt INTEGER NOT NULL DEFAULT 1,
    detail TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS route_override (
    override_id INTEGER PRIMARY KEY AUTOINCREMENT,
    inquiry_id TEXT NOT NULL REFERENCES inquiry(inquiry_id),
    actor TEXT NOT NULL,
    previous_destination TEXT,
    new_destination TEXT NOT NULL CHECK (
        new_destination IN ('crm', 'helpdesk', 'review_queue')
    ),
    reason TEXT NOT NULL,
    created_at TEXT NOT NULL
);
