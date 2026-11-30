"""Project adapter for installed scholar tools and the current service schema.

Does not modify the installed skill. API keys come from the environment or
Windows-encrypted local storage and are never printed. A partial service
failure exits with code 2.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import requests

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = Path.home() / ".codex/skills/math-modeling/tools/paper_search/scripts"
sys.path.insert(0, str(SCRIPTS))
from anysearch_academic import AnySearchAcademic
from hybrid_scholar import HybridScholar
from openalex_access import request_works
from openalex_scholar import OpenAlexScholar


class ConfiguredOpenAlex(OpenAlexScholar):
    def __init__(self):
        super().__init__(email=os.environ.get("OPENALEX_MAILTO"))
        self.health = {"status": "NOT_TESTED"}

    def search_papers(self, query, limit=8, **_kwargs):
        params = {"search": query, "per_page": min(limit, 200)}
        if self.email:
            params["mailto"] = self.email
        try:
            response, self.health = request_works(params)
            if not response.ok:
                return []
            papers = self._parse_results(response.json())
            self.health["parsed_records"] = len(papers)
            return papers
        except (requests.RequestException, ValueError, KeyError):
            self.health = {"status": "NETWORK_OR_SCHEMA_ERROR"}
            return []


class CurrentAnySearch(AnySearchAcademic):
    def __init__(self):
        super().__init__()
        self.health = {"status": "NOT_TESTED"}

    def call(self, tool, arguments):
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        response = requests.post(
            "https://api.anysearch.com/mcp",
            headers=headers,
            json={
                "jsonrpc": "2.0",
                "id": 1,
                "method": "tools/call",
                "params": {"name": tool, "arguments": arguments},
            },
            timeout=35,
        )
        response.raise_for_status()
        payload = response.json()
        if "error" in payload or payload.get("result", {}).get("isError"):
            raise ValueError("AnySearch RPC returned an error")
        return payload

    def search_papers(self, query, limit=8):
        try:
            capabilities = self.call("get_sub_domains", {"domains": ["academic"]})
            text = "\n".join(
                item.get("text", "")
                for item in capabilities.get("result", {}).get("content", [])
            )
            sections = re.findall(
                r"(?ms)^### (academic\.[\w]+)\s*\n(.*?)(?=^### |\Z)", text
            )
            routes = [
                name
                for name, description in sections
                if "paper search" in description.lower()
            ]
            if len(routes) != 1:
                raise ValueError("Cannot identify the current paper-search route")
            result = self.call(
                "search",
                {
                    "query": query,
                    "domain": "academic",
                    "sub_domain": routes[0],
                    "max_results": min(limit, 10),
                },
            )
            papers = self._parse_response(result)
            self.health = {
                "status": "PASS" if papers else "EMPTY_OR_UNPARSED",
                "route": routes[0],
                "parsed_records": len(papers),
                "note": "Candidate metadata only. Verify authors/year/venue on DOI or publisher pages before citation.",
            }
            return papers
        except (requests.RequestException, ValueError, KeyError):
            self.health = {"status": "NETWORK_OR_SCHEMA_ERROR"}
            return []


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--query", required=True)
    parser.add_argument("--limit", type=int, default=5, choices=range(1, 11))
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    scholar = HybridScholar()
    scholar.openalex = ConfiguredOpenAlex()
    scholar.anysearch = CurrentAnySearch()
    report = json.loads(
        scholar.results_to_json(scholar.search_papers(args.query, limit=args.limit))
    )
    report["engine_health"] = {
        "openalex": scholar.openalex.health,
        "anysearch": scholar.anysearch.health,
    }
    report["dual_engine_available"] = all(
        item["status"] == "PASS" for item in report["engine_health"].values()
    )
    report["checked_at"] = datetime.now(ZoneInfo("Asia/Shanghai")).isoformat()
    if args.output:
        destination = args.output.resolve()
        if not destination.is_relative_to(ROOT):
            raise ValueError("Output must stay inside this project")
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(
            json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["dual_engine_available"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
