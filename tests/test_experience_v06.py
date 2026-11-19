"""Exhibit OS v0.6 experience/itinerary metric regression tests."""
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import app
from experience_review import evaluate_itinerary
from general_layout import FeasibilityError, generate_layouts

ROOT = Path(__file__).resolve().parents[1]


def test_itinerary_requires_an_explicit_designer_sequence():
    assert evaluate_itinerary({"circulation": {}}, None)["status"] == "not_configured"


def test_graph_route_records_backtracking_without_aesthetic_score():
    graph = {
        "entrance_node_id": "ENT", "exit_node_id": "EXIT",
        "nodes": [
            {"id": "ENT", "point": [0, 0]},
            {"id": "A-Z1", "point": [1, 0]},
            {"id": "A-Z2", "point": [2, 0]},
            {"id": "EXIT", "point": [3, 0]},
        ],
        "edges": [
            {"from": "ENT", "to": "A-Z1"},
            {"from": "A-Z1", "to": "A-Z2"},
            {"from": "A-Z2", "to": "EXIT"},
        ],
    }
    forward = evaluate_itinerary({"circulation": graph}, ["Z1", "Z2"])
    backward = evaluate_itinerary({"circulation": graph}, ["Z2", "Z1"])
    assert forward["status"] == "computed_proxy"
    assert forward["itinerary_length_m"] == 3
    assert forward["repeated_segment_length_m"] == 0
    assert backward["itinerary_length_m"] == 5
    assert backward["repeated_segment_length_m"] == 2
    assert "score" not in backward


@pytest.mark.parametrize("bad", [["Z1", "Z1"], ["Z1", "UNKNOWN"], ["Z1"], "Z1,Z2"])
def test_invalid_visiting_sequence_fails_closed(bad):
    program = json.loads((ROOT / "examples" / "compact_72.json").read_text(encoding="utf-8"))
    program["visitor_sequence"] = bad
    with pytest.raises(FeasibilityError) as err:
        generate_layouts(program, 2)
    assert err.value.code == "VISITOR_SEQUENCE"


def test_real_geometry_candidates_are_ranked_only_when_requested():
    program = json.loads((ROOT / "examples" / "compact_72.json").read_text(encoding="utf-8"))
    output = generate_layouts(program, 3)
    lengths = [x["experience"]["itinerary_length_m"] for x in output["candidates"]]
    assert lengths == sorted(lengths)
    assert all(x["experience"]["sequence"] == ["Z1", "Z2", "Z3"] for x in output["candidates"])
    assert [x["experience"]["journey_distance_rank"] for x in output["candidates"]] == [1, 2, 3]

    del program["visitor_sequence"]
    unranked = generate_layouts(program, 1)
    assert unranked["candidates"][0]["experience"]["status"] == "not_configured"


def test_browser_api_returns_itinerary_metrics_and_explains_limits():
    client = TestClient(app.app)
    program = json.loads((ROOT / "examples" / "compact_72.json").read_text(encoding="utf-8"))
    reply = client.post("/api/general/generate", json={"program": program, "count": 2})
    assert reply.status_code == 200, reply.text
    options = reply.json()["candidates"]
    assert len(options) == 2
    assert options[0]["experience"]["status"] == "computed_proxy"
    assert options[0]["experience"]["itinerary_length_m"] > 0
    chosen = options[0]["id"]
    assert client.get(f"/api/general/candidates/{chosen}/data.json").json()["experience_review"]["status"] == "computed_proxy"
    page = client.get("/general")
    assert page.status_code == 200
    assert "experienceReview" in page.text
    assert "visitor_sequence" in page.text
