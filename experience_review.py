"""Read-only, evidence-bounded itinerary review for concept exhibition layouts.

Only graph geometry and a user-declared visitor sequence are evaluated. This is
not a creativity score, sightline simulation, egress study, or accessibility check.
"""
from __future__ import annotations

import heapq
import math


def evaluate_itinerary(model: dict, sequence: list[str] | None) -> dict:
    """Evaluate the walking distance for a specified order of zone access points.

    A missing sequence is NOT silently inferred from array order. We require the
    designer to explicitly define a narrative order before comparing experiences.
    """
    if not sequence:
        return {
            "status": "not_configured",
            "sequence": [],
            "note": "No visitor_sequence was supplied; journey-based ranking is unavailable."
        }

    graph = model["circulation"]
    points = {item["id"]: tuple(item["point"]) for item in graph["nodes"]}
    adjacency = {key: [] for key in points}
    edge_ids = {tuple(sorted((e['from'], e['to']))): e['id'] for e in graph['edges'] if e.get('id')}
    for edge in graph["edges"]:
        u, v = edge["from"], edge["to"]
        length = math.dist(points[u], points[v])
        adjacency[u].append((v, length))
        adjacency[v].append((u, length))

    stops = [graph["entrance_node_id"]] + ["A-" + zid for zid in sequence] + [graph["exit_node_id"]]
    if any(node not in points for node in stops):
        return {"status": "unavailable", "sequence": sequence, "reason": "Missing zone access anchor or portal"}

    def shortest(start: str, end: str):
        heap = [(0.0, start)]
        best = {start: 0.0}
        previous = {}
        while heap:
            dist, node = heapq.heappop(heap)
            if dist > best[node] + 1e-9:
                continue
            if node == end:
                path = [end]
                while path[-1] != start:
                    path.append(previous[path[-1]])
                return dist, path[::-1]
            for nxt, cost in adjacency[node]:
                new = dist + cost
                if new < best.get(nxt, math.inf) - 1e-9:
                    best[nxt] = new
                    previous[nxt] = node
                    heapq.heappush(heap, (new, nxt))
        return math.inf, []

    distance = 0.0
    direct_lower_bound = 0.0
    used_segments: dict[tuple[str, str], int] = {}
    traversed_segments: dict[tuple[str, str], float] = {}
    leg_lengths = []
    for start, end in zip(stops, stops[1:]):
        length, path = shortest(start, end)
        if not path:
            return {"status": "unavailable", "sequence": sequence, "reason": f"No graph route between {start} and {end}"}
        distance += length
        direct_lower_bound += math.dist(points[start], points[end])
        leg_lengths.append({"from": start, "to": end, "distance_m": round(length, 2)})
        for a, b in zip(path, path[1:]):
            key = tuple(sorted((a, b)))
            used_segments[key] = used_segments.get(key, 0) + 1
            traversed_segments[key] = math.dist(points[a], points[b])

    unique_length = sum(traversed_segments.values())
    repeated_length = sum((used_segments[key] - 1) * length for key, length in traversed_segments.items())
    return {
        "status": "computed_proxy",
        "sequence": list(sequence),
        "itinerary_length_m": round(distance, 2),
        "straight_line_lower_bound_m": round(direct_lower_bound, 2),
        "detour_ratio": round(distance / direct_lower_bound, 3) if direct_lower_bound > 1e-9 else None,
        "repeated_segment_length_m": round(repeated_length, 2),
        "route_edge_ids": sorted(edge_ids[key] for key in used_segments if key in edge_ids),
        "repeated_edge_ids": sorted(edge_ids[key] for key, n in used_segments.items() if n > 1 and key in edge_ids),
        "unique_route_segment_length_m": round(unique_length, 2),
        "repeated_travel_pct": round(100 * repeated_length / distance, 1) if distance > 1e-9 else 0.0,
        "legs": leg_lengths,
        "interpretation": "Geometric itinerary proxy only. Shorter is not inherently better for exhibition storytelling.",
        "not_assessed": [
            "whether a visitor actually follows this order",
            "visibility, emotion, dwell times, crowd flow, accessible passage, legal egress"
        ]
    }
