# ─── DEPRECATED — DO NOT USE ─────────────────────────────────────────────────
#
# This module contains the original keyword-based router that was replaced by
# the LLM-powered intent_service.detect_intent() as of the conversational
# architecture audit.
#
# route_question() is NOT called anywhere in the codebase. It is kept here
# only as a historical reference. If you are tempted to call it, use
# services.intent_service.detect_intent() instead — it handles all the same
# cases and many more, without hardcoded keyword lists.
#
# ─────────────────────────────────────────────────────────────────────────────

def route_question(question: str):
    """
    DEPRECATED: Hardcoded keyword router.

    Use services.intent_service.detect_intent() instead.
    This function is never called and will be removed in a future cleanup.
    """
    raise NotImplementedError(
        "route_question() is deprecated. "
        "Use services.intent_service.detect_intent() instead."
    )