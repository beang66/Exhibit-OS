"""Declared narrative stops, separate from physical route/access certification."""
from __future__ import annotations


ZONE_ROLES = ("public", "partner", "operational")


def zone_role(zone: dict) -> str:
    role = zone.get("role", "operational" if zone.get("code") == "ZN-BOH" else "public")
    if role not in ZONE_ROLES:
        raise ValueError(f'{zone.get("id", "zone")}: role must be public, partner or operational')
    return role


def visitor_zone_sequence(zones: list[dict], requested_sequence=None) -> list[str]:
    roles = {zone["id"]: zone_role(zone) for zone in zones}
    # The legacy CASE-001 circulation code is a passage, not a narrative stop.
    passages = {zone["id"] for zone in zones if zone.get("code") == "ZN-COR"}
    if requested_sequence is None:
        sequence = [zone["id"] for zone in zones
                    if roles[zone["id"]] == "public" and zone["id"] not in passages]
        if not sequence:
            raise ValueError("At least one public experience zone is required")
        return sequence
    if (not isinstance(requested_sequence, list) or len(requested_sequence) < 2
            or any(not isinstance(zone_id, str) for zone_id in requested_sequence)
            or len(set(requested_sequence)) != len(requested_sequence)):
        raise ValueError("Declared visitor sequence needs at least two distinct zone IDs; omit it when unspecified")
    for zone_id in requested_sequence:
        if zone_id not in roles:
            raise ValueError(f"{zone_id}: visitor zone does not exist")
        if roles[zone_id] == "operational" or zone_id in passages:
            raise ValueError(f"{zone_id}: operational or circulation space cannot be a visitor stop")
    return list(requested_sequence)


def validate_concept_scope(model: dict, concept: dict) -> list[str]:
    expected = visitor_zone_sequence(model["zones"], model.get("visitor_sequence"))
    sequence = concept.get("sequence")
    if (not isinstance(sequence, list) or any(not isinstance(zone_id, str) for zone_id in sequence)
            or len(sequence) != len(expected) or set(sequence) != set(expected)):
        raise ValueError("Concept must visit each declared visitor zone exactly once, without adding excluded zones")
    if concept.get("hero_zone_id") not in sequence:
        raise ValueError("Concept hero must be one of its visitor stops")
    return list(sequence)


def sync_story_scenes(model: dict, sequence: list[str]) -> None:
    order = {zone_id: index + 1 for index, zone_id in enumerate(sequence)}
    included = [scene for scene in model["scenes"] if scene["zone_id"] in order]
    if (len(included) != len(sequence)
            or {scene["zone_id"] for scene in included} != set(sequence)):
        raise ValueError("Visitor scenes do not match this scope; regenerate the candidate")
    removed = {scene["id"] for scene in model["scenes"] if scene["zone_id"] not in order}
    for scene in included:
        scene["order"] = order[scene["zone_id"]]
    model["scenes"] = sorted(included, key=lambda scene: scene["order"])
    for zone in model["zones"]:
        zone["scene_ids"] = [scene["id"] for scene in model["scenes"] if scene["zone_id"] == zone["id"]]
    for deliverable in model.get("deliverables", []):
        deliverable["depends_on"] = [entity for entity in deliverable["depends_on"] if entity not in removed]
