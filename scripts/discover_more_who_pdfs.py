"""Discover a second batch of English WHO IRIS PDF bitstreams."""

from __future__ import annotations

import json

from discover_who_pdfs import discover


QUERIES = (
    "guideline protecting promoting supporting breastfeeding facilities maternity newborn",
    "Immunization Agenda 2030 strategic framework",
    "pocket book hospital care for children WHO",
    "global report on diabetes WHO",
    "WHO report tobacco epidemic",
    "global action plan dementia public health response",
    "WHO self-care interventions guideline",
    "WHO digital interventions health system strengthening guideline",
    "consolidated guidelines HIV prevention diagnosis treatment care monitoring",
    "WHO hepatitis B C testing treatment guideline",
    "WHO cancer control guide",
    "WHO child growth standards guideline",
)


def main() -> None:
    for query in QUERIES:
        try:
            print(json.dumps(discover(query), ensure_ascii=False))
        except Exception as exc:
            print(json.dumps({"query": query, "error": str(exc)}))


if __name__ == "__main__":
    main()
