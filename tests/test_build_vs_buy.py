from copy import deepcopy
from pathlib import Path
import unittest

from groot.build_vs_buy import (
    calculate_weighted_scores,
    load_build_vs_buy,
    validate_build_vs_buy,
)


PROJECT_ROOT = Path(__file__).resolve().parents[1]


class BuildVsBuyEvaluationTests(unittest.TestCase):
    def test_weighted_scores_are_reproducible_but_not_a_winner_claim(self) -> None:
        evaluation = load_build_vs_buy(PROJECT_ROOT)
        self.assertEqual(
            calculate_weighted_scores(evaluation),
            {"groot": 3.3, "palantir": 3.8, "hybrid": 3.6},
        )
        self.assertEqual(
            evaluation["recommendation"]["status"],
            "conditional-no-universal-winner",
        )

    def test_missing_quote_prohibits_monetary_tco_claim(self) -> None:
        evaluation = load_build_vs_buy(PROJECT_ROOT)
        altered = deepcopy(evaluation)
        altered["tcoAssumptions"]["currencyModel"] = "USD-total"
        with self.assertRaisesRegex(ValueError, "without a vendor quote"):
            validate_build_vs_buy(altered)

    def test_unrun_pilot_cannot_be_changed_into_a_universal_winner(self) -> None:
        evaluation = load_build_vs_buy(PROJECT_ROOT)
        altered = deepcopy(evaluation)
        altered["recommendation"]["status"] = "palantir-wins"
        with self.assertRaisesRegex(ValueError, "prohibit a universal winner"):
            validate_build_vs_buy(altered)

    def test_palantir_capability_claims_use_official_sources(self) -> None:
        evaluation = load_build_vs_buy(PROJECT_ROOT)
        self.assertGreaterEqual(len(evaluation["officialSources"]), 7)
        self.assertTrue(
            all(
                source["url"].startswith("https://www.palantir.com/")
                for source in evaluation["officialSources"]
            )
        )


if __name__ == "__main__":
    unittest.main()
