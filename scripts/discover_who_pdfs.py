"""Discover English WHO IRIS PDF bitstreams for a curated title list."""

from __future__ import annotations

import json
import re
import urllib.parse
import urllib.request


QUERIES = (
    "World mental health report transforming mental health for all",
    "Global oral health status report",
    "Guideline protecting promoting and supporting breastfeeding",
    "Immunization Agenda 2030",
    "consolidated guidelines on tuberculosis",
    "WHO guidelines for malaria",
    "global report on drowning",
    "global status report on road safety 2023",
    "WHO air quality guidelines",
    "global status report on physical activity 2022",
    "global report on diabetes",
    "global hepatitis report 2024",
    "antimicrobial resistance global action plan",
    "consolidated guidelines on HIV prevention diagnosis treatment care monitoring",
    "children adolescents living with HIV guidelines",
    "pocket book hospital care for children",
    "maternal newborn care recommendations",
    "WHO self-care interventions guideline",
    "WHO digital interventions health system strengthening guideline",
    "global action plan dementia public health response",
)


def _get_json(url: str) -> dict:
    with urllib.request.urlopen(url, timeout=60) as response:
        return json.load(response)


def discover(query: str) -> dict[str, object]:
    api_url = "https://iris.who.int/server/api/discover/search/objects?" + urllib.parse.urlencode(
        {"query": query, "dsoType": "item", "size": 5}
    )
    result = _get_json(api_url)
    objects = result["_embedded"]["searchResult"]["_embedded"]["objects"]
    for obj in objects:
        item = obj["_embedded"]["indexableObject"]
        item_url = f"https://iris.who.int/items/{item['uuid']}"
        with urllib.request.urlopen(item_url, timeout=60) as response:
            html = response.read().decode("utf-8", "ignore")
        pattern = (
            r'<a[^>]+href="(/bitstreams/[0-9a-f-]+/download)"[^>]*>'
            r'.*?<span[^>]*>([^<]*(?:eng|en)[^<]*\.pdf)</span>'
        )
        matches = re.findall(pattern, html, flags=re.IGNORECASE | re.DOTALL)
        if matches:
            path, filename = matches[0]
            return {
                "query": query,
                "title": item["name"],
                "uuid": item["uuid"],
                "handle": item.get("handle"),
                "filename": filename.strip(),
                "download_uri": f"https://iris.who.int{path}",
            }
    return {"query": query, "hit": None}


def main() -> None:
    for query in QUERIES:
        try:
            print(json.dumps(discover(query), ensure_ascii=False))
        except Exception as exc:
            print(json.dumps({"query": query, "error": str(exc)}))


if __name__ == "__main__":
    main()
