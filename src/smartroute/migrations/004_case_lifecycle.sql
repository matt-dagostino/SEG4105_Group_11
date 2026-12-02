-- Expand case_state lifecycle statuses: resolved, completed, and error
-- (error was already used by the app; CHECK now matches).

PRAGMA foreign_keys = OFF;

CREATE TABLE case_state_new (
    inquiry_id TEXT PRIMARY KEY NOT NULL REFERENCES inquiry(inquiry_id),
    status TEXT NOT NULL CHECK (
        status IN (
            'open',
            'answered',
            'qualifying',
            'routed',
            'review',
            'taken_over',
            'error',
            'resolved',
            'completed'
        )
    ),
    provider_mode TEXT NOT NULL DEFAULT 'mock',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    routing_reason TEXT,
    question_fingerprint TEXT
);

INSERT INTO case_state_new(
    inquiry_id, status, provider_mode, created_at, updated_at,
    routing_reason, question_fingerprint
)
SELECT
    inquiry_id, status, provider_mode, created_at, updated_at,
    routing_reason, question_fingerprint
FROM case_state;

DROP TABLE case_state;
ALTER TABLE case_state_new RENAME TO case_state;

PRAGMA foreign_keys = ON;
