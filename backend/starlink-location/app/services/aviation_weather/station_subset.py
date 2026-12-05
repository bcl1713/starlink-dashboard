"""Bound station snapshots while keeping reports at selected route airfields."""

import json
import math

MAX_STATION_BYTES = 1024**2


def _encoded(collection):
    return json.dumps(
        collection, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode()


def _distance_km(point, coordinates):
    lon1, lat1 = point
    lon2, lat2 = coordinates
    lat_delta = math.radians(lat2 - lat1)
    lon_delta = math.radians(lon2 - lon1)
    h = (
        math.sin(lat_delta / 2) ** 2
        + math.cos(math.radians(lat1))
        * math.cos(math.radians(lat2))
        * math.sin(lon_delta / 2) ** 2
    )
    return 12742 * math.asin(math.sqrt(min(1, h)))


def bounded_station_collection(collection, endpoints):
    """Return a <=1 MiB collection, putting nearby endpoint reports first."""
    body = _encoded(collection)
    if len(body) <= MAX_STATION_BYTES:
        return collection, body

    features = collection["features"]
    preferred = []
    for endpoint in endpoints:
        nearest = None
        distance = 10
        for feature in features:
            if feature["geometry"]["type"] != "Point":
                continue
            candidate = _distance_km(endpoint, feature["geometry"]["coordinates"])
            if candidate <= distance:
                nearest, distance = feature, candidate
        if nearest is not None and nearest not in preferred:
            preferred.append(nearest)

    buckets = {}
    for feature in features:
        lon, lat = feature["geometry"]["coordinates"]
        cell = (int((lat + 90) // 10), int((lon + 180) // 10))
        buckets.setdefault(cell, []).append(feature)
    spread = [buckets[key] for key in sorted(buckets)]
    preferred_ids = {feature["id"] for feature in preferred}
    ordered = preferred + [
        feature
        for rank in range(max(map(len, spread), default=0))
        for bucket in spread
        if rank < len(bucket)
        for feature in [bucket[rank]]
        if feature["id"] not in preferred_ids
    ]

    low, high = 0, len(features)
    while low < high:
        middle = (low + high + 1) // 2
        trial = {
            **collection,
            "features": ordered[:middle],
            "feed_completeness": "partial",
            "omitted_features": collection.get("omitted_features", 0)
            + len(features)
            - middle,
        }
        if len(_encoded(trial)) <= MAX_STATION_BYTES:
            low = middle
        else:
            high = middle - 1
    result = {
        **collection,
        "features": ordered[:low],
        "feed_completeness": "partial",
        "omitted_features": collection.get("omitted_features", 0) + len(features) - low,
    }
    return result, _encoded(result)
