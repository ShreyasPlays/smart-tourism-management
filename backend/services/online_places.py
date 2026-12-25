"""On-demand Google Maps results for a destination's online guide."""
import json
import os
from urllib.error import URLError
from urllib.request import Request, urlopen


def online_places(destination, kind):
    key = os.getenv("GOOGLE_PLACES_API_KEY")
    if not key:
        return {"status": "unconfigured", "places": []}
    area = f"{destination['city']}, {destination['state']}, {destination['country']}"
    agencies = kind == "agencies"
    query = f"travel agencies in {area}" if agencies else f"tourist attractions in {area}"
    fields = "places.displayName,places.rating,places.userRatingCount,places.googleMapsUri,places.attributions"
    if not agencies:
        fields += ",places.reviews"
    payload = {"textQuery": query, "pageSize": 5, "languageCode": "en"}
    if agencies:
        payload.update(includedType="travel_agency", strictTypeFiltering=True)
    req = Request("https://places.googleapis.com/v1/places:searchText",
                  data=json.dumps(payload).encode(), headers={"Content-Type": "application/json",
                  "X-Goog-Api-Key": key, "X-Goog-FieldMask": fields})
    try:
        with urlopen(req, timeout=5) as response:
            places = json.load(response).get("places", [])
    except (OSError, URLError, ValueError):
        return {"status": "unavailable", "places": []}
    places.sort(key=lambda p: (p.get("rating", 0), p.get("userRatingCount", 0)), reverse=True)
    return {"status": "ok", "places": places[:3]}
