"""Store namespace layout — the shared contract between memory *writers* (the
graph's recall/memorize/summarize nodes) and *readers* (the episodic search tool).

Both namespaces are keyed by ``user_id`` and hold items shaped ``{"text": ...}`` so
the store's vector index can search their ``text`` field.
"""

from __future__ import annotations

MEMORY_NAMESPACE = "memories"  # durable user facts / preferences (memorize -> recall)
SUMMARY_NAMESPACE = "summaries"  # one summary per conversation (summarize node)
