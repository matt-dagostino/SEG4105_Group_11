-- SmartRoute read-only examples. Paths assume the Compose DB at /data/smartroute.db
-- or a local data/smartroute.db after migrate + seed.

-- Open / actionable cases
SELECT i.inquiry_id, cs.status, d.destination, cs.updated_at
FROM inquiry i
LEFT JOIN case_state cs ON cs.inquiry_id = i.inquiry_id
LEFT JOIN dispatch d ON d.inquiry_id = i.inquiry_id
WHERE COALESCE(cs.status, 'open') NOT IN ('answered', 'resolved', 'completed')
ORDER BY cs.updated_at DESC;

-- FAQ catalog for the Knowledge admin
SELECT faq_id, title, phrase, answer
FROM faq
ORDER BY faq_id;

-- FAQ grounding join: inquiry that cited an approved answer
SELECT i.inquiry_id, i.intent, f.faq_id, f.title, f.answer
FROM inquiry i
JOIN faq f ON f.faq_id = i.faq_id
ORDER BY i.inquiry_id;

-- Receipt retry evidence
SELECT inquiry_id, destination, attempt, status, remote_id, created_at
FROM dispatch_receipt
ORDER BY inquiry_id, attempt;

-- Override audit trail
SELECT inquiry_id, actor, previous_destination, new_destination, reason, created_at
FROM route_override
ORDER BY created_at DESC;
