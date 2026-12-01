"""Unverified reference provenance and bounded narrative checks for concept candidates.

No network research is performed: a supplied source is an attribution, not proof.
"""
from __future__ import annotations
from urllib.parse import urlsplit
from visitor_scope import validate_concept_scope


def normalize_references(raw, zone_ids: set[str]) -> list[dict]:
    if raw is None:
        return []
    if not isinstance(raw, list) or len(raw) > 30:
        raise ValueError("references must be an array of at most 30 source records")
    result = []
    seen = set()
    allowed = {"id", "title", "source", "observation", "zone_id", "source_url"}
    for item in raw:
        if not isinstance(item, dict) or set(item) - allowed:
            raise ValueError("Each reference must be an object with supported source fields")
        record = {}
        for key, cap in (("id", 60), ("title", 160), ("source", 300),
                         ("observation", 1000), ("zone_id", 60), ("source_url", 1000)):
            value = item.get(key, "")
            if not isinstance(value, str) or len(value) > cap:
                raise ValueError(f"Invalid reference {key}")
            record[key] = value.strip()
        if not all(record[key] for key in ("id", "title", "source", "observation")):
            raise ValueError("Each reference needs id, title, source and observation")
        if record["id"] in seen:
            raise ValueError("Duplicate reference ID: " + record["id"])
        if record["zone_id"] and record["zone_id"] not in zone_ids:
            raise ValueError("Reference zone_id does not exist in this space program")
        if record["source_url"]:
            url=urlsplit(record["source_url"])
            if url.scheme != "https" or not url.netloc or "@" in url.netloc:
                raise ValueError("Reference source_url must be a valid https URL without credentials")
        if any(c in record["source_url"] for c in ('"', "'", '<', '>', ' ', '\\')):
            raise ValueError("Unsafe characters in reference source_url")
        record["verification_status"] = "user_supplied_unverified"
        seen.add(record["id"])
        result.append(record)
    return result


def planning_review(model: dict) -> dict:
    """Return inspectable non-scored checks, based only on supplied facts."""
    options = model.get("concept_options") or []
    selected = next((o for o in options
                     if o["id"] == model.get("selected_concept_id")), None)
    refs = model.get("reference_evidence") or []
    findings = []

    def finding(code, axis, severity, observation, action, reference_ids=None):
        findings.append({"code": code, "axis": axis, "severity": severity,
                         "observation": observation, "action": action,
                         "reference_ids": reference_ids or []})

    if not selected:
        finding("CONCEPT_NOT_SELECTED", "experience", "review",
                "No concept is selected", "Compare concepts and choose one before submission")
    else:
        seq = selected.get("sequence", [])
        try:
            validate_concept_scope(model, selected)
        except ValueError as exc:
            finding("STORY_SEQUENCE_INVALID", "experience", "blocker",
                    str(exc),
                    "Use the declared visitor scope and a hero within it; keep operational spaces outside the story")
        ordered_scenes = [s["zone_id"] for s in sorted(model["scenes"], key=lambda x: x["order"])]
        if ordered_scenes != seq:
            finding("STORY_SCENE_MISMATCH", "experience", "blocker",
                    "Spatial scenes are not ordered according to the selected storyline",
                    "Synchronize scene order before exporting the proposal")

        hero = selected.get("hero_zone_id")
        contextual = [r["id"] for r in refs if r["zone_id"] in ("", hero)]
        if not contextual:
            finding("HERO_REFERENCE_MISSING", "evidence", "review",
                    f"No reference has been assigned to the concept's hero zone {hero}",
                    "Add a relevant, attributed precedent or mark the hypothesis unsupported")
        journey = model.get("experience_review") or {}
        if (journey.get("status") != "computed_proxy"
                or journey.get("sequence") != seq):
            finding("JOURNEY_NOT_RECALCULATED", "circulation", "review",
                    "No geometric itinerary exists for the selected storyline",
                    "Recalculate the planned route; do not infer real visitor behavior")
        else:
            finding("JOURNEY_DISTANCE_PROXY", "circulation", "info",
                    f"Conceptual walking distance {journey['itinerary_length_m']}m; "
                    f"repeated segment {journey['repeated_segment_length_m']}m",
                    "Review sightlines, experience intensity, crowding and accessibility on site")

    if refs:
        decisions={r["reference_id"]:r for r in model.get("human_source_reviews",[])
                   if r["source_revision"] == model["revision"]}
        unchecked=[r["id"] for r in refs if r["id"] not in decisions]
        disputed=[key for key,review in decisions.items()
                  if review["source_fidelity"] == "conflicting"]
        unclear_rights=[key for key,review in decisions.items()
                        if review["rights_status"] != "reviewer_reports_permission"]
        if unchecked:
            finding("SOURCE_REVIEW_PENDING","evidence","review",
                    f"{len(unchecked)} user sources have no documented source review",
                    "Compare the cited source with the stated observation; record the reviewer and rationale",unchecked)
        if disputed:
            finding("SOURCE_CONFLICT","evidence","blocker",
                    f"{len(disputed)} source observations were disputed by their reviewers",
                    "Resolve the contradiction before using those references as evidence",disputed)
        if unclear_rights:
            finding("REFERENCE_RIGHTS_UNCLEAR","evidence","review",
                    f"{len(unclear_rights)} checked references lack reported permission",
                    "Confirm permitted uses and obtain the necessary licenses",unclear_rights)
        if decisions:
            finding("HUMAN_SOURCE_REVIEW_ONLY","evidence","info",
                    f"{len(decisions)} source reviews recorded by people; no independent verification",
                    "Treat the review as an attributable human statement, not certification",list(decisions))
        finding("REFERENCES_UNVERIFIED", "evidence", "review",
                f"{len(refs)} user-provided references; none independently verified",
                "Confirm authorship, relevance, licensing and source accuracy before external claims",
                [r["id"] for r in refs])
    else:
        finding("NO_REFERENCE_SOURCES", "evidence", "review",
                "No research sources or user observations were supplied",
                "Provide documented references before claiming an evidence-based proposal")

    if selected:
        reviews={r["concept_id"]:r for r in model.get("expert_reviews",[])
                 if r["source_revision"] == model["revision"]}
        if selected["id"] not in reviews:
            finding("BX_REVIEW_PENDING","experience","review",
                    f"No BX reviewer assessment has been recorded for {selected['id']}",
                    "Have a human assess message, audience, story and spatial feasibility")
        else:
            finding("HUMAN_BX_ASSESSMENT_ONLY","experience","info",
                    f"Human BX assessment recorded for {selected['id']} by {reviews[selected['id']]['reviewer']}",
                    "Review axis rationales; do not treat subjective ratings as certified performance")
    if not model.get("brief", {}).get("budget"):
        finding("BUDGET_NOT_ESTIMATED", "delivery", "review",
                "Budget envelope has not been supplied",
                "Obtain realistic supplier quotes and production scope")
    return {"status": "unapproved_planning_review", "source_revision": model["revision"],
            "selected_concept_id": model.get("selected_concept_id"),
            "reference_count": len(refs), "findings": findings,
            "note": "No independent research, brand approval, UX test, rights review or safety certification"}
