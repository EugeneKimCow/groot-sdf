from __future__ import annotations

import unittest

from groot.query_cli import parse_parameters


class QueryCliTests(unittest.TestCase):
    def test_parameters_are_parsed_without_raw_query_support(self) -> None:
        self.assertEqual(
            parse_parameters(["planId=DEMO-PLAN-DEMAND-v1"]),
            {"planId": "DEMO-PLAN-DEMAND-v1"},
        )
        with self.assertRaisesRegex(ValueError, "NAME=VALUE"):
            parse_parameters(["raw query"])
        with self.assertRaisesRegex(ValueError, "unique non-empty"):
            parse_parameters(["planId=A", "planId=B"])


if __name__ == "__main__":
    unittest.main()
