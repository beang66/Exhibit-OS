"""Four-corner comparison without coordinate-sort assumptions or Blender imports."""
import math
from itertools import permutations


def compare_corners(actual, expected, tolerance_m):
    """Minimise the largest coordinate error over all 24 one-to-one matches."""
    def serializable(points):
        return [[value if type(value) in (int, float) and math.isfinite(value) else None
                 for value in point] if isinstance(point, (list, tuple)) else None
                for point in points]

    actual, expected = list(actual), list(expected)
    result = {'ok': False, 'reason': 'corner_count',
              'actual_corners': serializable(actual), 'expected_corners': serializable(expected),
              'matched_corners': None, 'max_error_m': None, 'tolerance_m': tolerance_m}
    if len(actual) != 4 or len(expected) != 4:
        return result
    if any(not isinstance(point, (list, tuple)) or len(point) != 2
           or any(type(value) not in (int, float) or not math.isfinite(value) for value in point)
           for point in actual + expected):
        result['reason'] = 'non_finite_or_invalid_coordinate'
        return result
    if len({tuple(point) for point in actual}) != 4 or len({tuple(point) for point in expected}) != 4:
        result['reason'] = 'duplicate_corner'
        return result

    def error(pairing):
        return max(abs(a[axis] - b[axis]) for a, b in zip(actual, pairing) for axis in (0, 1))

    matched = min(permutations(expected), key=error)
    result['max_error_m'] = error(matched)
    result['matched_corners'] = [list(point) for point in matched]
    result['ok'] = result['max_error_m'] <= tolerance_m
    result['reason'] = 'matched' if result['ok'] else 'coordinate_mismatch'
    return result
