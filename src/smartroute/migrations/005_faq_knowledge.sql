-- Persist FAQ paraphrases/excludes so the admin knowledge base can drive retrieval.

ALTER TABLE faq ADD COLUMN paraphrases TEXT NOT NULL DEFAULT '[]';
ALTER TABLE faq ADD COLUMN exclude TEXT NOT NULL DEFAULT '[]';
