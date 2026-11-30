"""Verify credential privacy and quota handling without making API requests."""

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import openalex_access as access
import requests


def response(status, payload, retry=None):
    result = requests.Response()
    result.status_code = status
    result._content = json.dumps(payload).encode("utf-8")
    if retry is not None:
        result.headers["Retry-After"] = str(retry)
    return result


class OpenAlexAccessTests(unittest.TestCase):
    def test_dpapi_roundtrip_avoids_plaintext(self):
        parent = access.ROOT / "setup_validation/artifacts"
        parent.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=parent) as directory:
            file = Path(directory) / "key.dpapi"
            value = "synthetic-test-key-not-a-real-credential"
            with (
                patch.object(access, "KEY_FILE", file),
                patch.dict(os.environ, {"OPENALEX_API_KEY": ""}),
            ):
                access.store_api_key(value)
                self.assertNotIn(value.encode(), file.read_bytes())
                self.assertEqual(access.load_api_key(), (value, "windows_dpapi"))

    def test_key_uses_header_not_query_or_health(self):
        value = "synthetic-header-key"
        with (
            patch.object(access, "load_api_key", return_value=(value, "test")),
            patch.object(
                access.requests, "get", return_value=response(200, {"results": []})
            ) as get,
        ):
            _, health = access.request_works({"search": "test", "per_page": 1})
            call = get.call_args
            self.assertNotIn("api_key", call.kwargs["params"])
            self.assertEqual(call.kwargs["headers"]["Authorization"], "Bearer " + value)
            self.assertNotIn(value, json.dumps(health))

    def test_daily_budget_is_not_retried(self):
        limited = response(
            429, {"dailyRemainingUsd": 0, "message": "Insufficient budget"}, 3600
        )
        with (
            patch.object(access, "load_api_key", return_value=(None, "anonymous")),
            patch.object(access.requests, "get", return_value=limited) as get,
            patch.object(access.time, "sleep") as sleep,
        ):
            _, health = access.request_works({"search": "test"})
            self.assertEqual(health["status"], "DAILY_BUDGET_EXHAUSTED")
            self.assertEqual(get.call_count, 1)
            sleep.assert_not_called()

    def test_short_rate_limit_retries_respect_delay(self):
        with (
            patch.object(access, "load_api_key", return_value=("synthetic", "test")),
            patch.object(
                access.requests,
                "get",
                side_effect=[
                    response(429, {"error": "Too many requests"}, 2),
                    response(200, {"results": []}),
                ],
            ) as get,
            patch.object(access.time, "sleep") as sleep,
        ):
            _, health = access.request_works({"search": "test"})
            self.assertEqual(health["status"], "PASS")
            self.assertEqual(get.call_count, 2)
            sleep.assert_called_once_with(2)

    def test_authentication_errors_are_not_retried(self):
        with (
            patch.object(access, "load_api_key", return_value=("synthetic", "test")),
            patch.object(
                access.requests,
                "get",
                return_value=response(403, {"code": "key_not_activated"}),
            ) as get,
        ):
            _, health = access.request_works({"search": "test"})
            self.assertEqual(health["status"], "AUTHENTICATION_REQUIRED")
            self.assertEqual(get.call_count, 1)


if __name__ == "__main__":
    unittest.main()
