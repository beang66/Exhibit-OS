"""Revision-bound human source checks and qualitative BX concept assessments.

Manual attestations are not external fact checking or rights certification.
"""
from __future__ import annotations
from datetime import datetime, timezone

AXES = {
    "message_clarity": "Brand message clarity",
    "audience_fit": "Visitor / audience relevance",
    "experience_sequence": "Narrative and experience sequence",
    "spatial_feasibility": "Spatial / operational feasibility",
}
VERDICTS = {"consistent_with_source", "conflicting", "insufficient_evidence"}
RIGHTS = {"unknown", "permission_required", "reviewer_reports_permission", "restricted"}


def _when():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def reference_review(model: dict, reference_id: str, verdict: str, rights_status: str,
                     reviewer: str, note: str) -> dict:
    if reference_id not in {r["id"] for r in model.get("reference_evidence", [])}:
        raise ValueError("Review references an unknown source ID")
    if verdict not in VERDICTS or rights_status not in RIGHTS:
        raise ValueError("Unknown source fidelity or rights review status")
    if not 2 <= len(reviewer.strip()) <= 80 or not 15 <= len(note.strip()) <= 1500:
        raise ValueError("Reviewer (2-80) and source reasoning (15-1500 chars) required")
    decision = {
        "reference_id": reference_id,
        "source_fidelity": verdict,
        "rights_status": rights_status,
        "reviewer": reviewer.strip(),
        "rationale": note.strip(),
        "reviewed_at_utc": _when(),
        "source_revision": model["revision"],
        "status": "human_attestation_not_independent_verification",
    }
    model.setdefault("human_source_reviews", []).append(decision)
    return decision


def expert_review(model: dict, concept_id: str, reviewer: str,
                  scores: dict, reasons: dict, next_action: str) -> dict:
    if concept_id not in {c["id"] for c in model.get("concept_options", [])}:
        raise ValueError("Review references an unknown concept ID")
    if not 2 <= len(reviewer.strip()) <= 80 or not 15 <= len(next_action.strip()) <= 1200:
        raise ValueError("Reviewer (2-80) and actionable next step (15-1200 chars) required")
    if not isinstance(scores, dict) or set(scores) != set(AXES):
        raise ValueError("Four BX axis ratings are required")
    if not isinstance(reasons, dict) or set(reasons) != set(AXES):
        raise ValueError("Each BX axis needs a written rationale")
    for axis in AXES:
        if type(scores[axis]) is not int or not 1 <= scores[axis] <= 5:
            raise ValueError(f"{axis}: human review score must be an integer 1-5")
        reason = reasons[axis]
        if not isinstance(reason, str) or not 15 <= len(reason.strip()) <= 1200:
            raise ValueError(f"{axis}: a concrete rationale (15-1200 chars) is required")
    decision = {
        "concept_id": concept_id,
        "reviewer": reviewer.strip(),
        "axis_ratings": dict(scores),
        "axis_rationales": {key: reasons[key].strip() for key in AXES},
        "recommended_revision": next_action.strip(),
        "reviewed_at_utc": _when(),
        "source_revision": model["revision"],
        "status": "human_qualitative_review_not_certification",
        "rubric": "1=weak / 2=limited / 3=mixed / 4=promising / 5=well-supported by reviewer; subjective",
        "not_evaluated": ["legal approval", "independent factual review", "crowd safety"],
    }
    model.setdefault("expert_reviews", []).append(decision)
    return decision
