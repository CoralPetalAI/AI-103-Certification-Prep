"""The draft-claim store (added in Project 3): each baggage claim the intake assistant completes, stored as a draft for
the claims team. Drafts only: one per idempotency key (Lesson 5.5), no approve or pay route, and a draft sent as approved
is refused. Drafts live in memory and start empty on each start.

Off by default, so the API description Module 5 reads stays as it was: `python -m nexa_air_api --with claims`.
"""
from fastapi import Header, HTTPException


def add_claims(app):
    drafts = {}

    @app.post("/baggage/claims", status_code=201, operation_id="store_draft_claim", summary="Store a draft claim")
    def store_draft(claim: dict, idempotency_key: str = Header(...)):
        if claim.get("status", "draft") != "draft":
            raise HTTPException(422, "drafts only: a person approves or pays a claim")
        if idempotency_key not in drafts:
            drafts[idempotency_key] = {"draft": f"DRAFT-{len(drafts) + 1:04d}", "status": "draft", "claim": claim}
        return {k: drafts[idempotency_key][k] for k in ("draft", "status")}

    app.state.drafts = drafts
    return app
