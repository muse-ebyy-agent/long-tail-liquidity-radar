import unittest

from radar import scoring


def make_token(**overrides):
    token = {
        "token_address": "TestMint1111111111111111111111111111111111",
        "token_name": "Test", "token_symbol": "TST",
        "liquidity_usd": 500_000.0, "total_liquidity_usd": 500_000.0, "pool_count": 2,
        "fdv_usd": 2_000_000.0, "volume_h24_usd": 300_000.0,
        "change_h1_pct": 1.0, "change_h6_pct": 4.0, "change_h24_pct": 12.0,
        "tx_h24_buys": 800, "tx_h24_sells": 700,
        "pool_created_at": "2026-09-01T00:00:00Z",
    }
    token.update(overrides)
    return token


class TestScoring(unittest.TestCase):
    def test_trap_classification(self):
        token = make_token(
            liquidity_usd=5_000.0, total_liquidity_usd=5_000.0, pool_count=1,
            fdv_usd=3_000_000.0, volume_h24_usd=120_000.0,
            change_h1_pct=20.0, change_h6_pct=60.0, change_h24_pct=170.0,
            tx_h24_buys=900, tx_h24_sells=500,
            pool_created_at="2026-12-03T00:00:00Z",
        )
        mint = {"found": True, "mint_authority_active": True, "freeze_authority_active": True}
        scored = scoring.score_token(token, mint)
        self.assertEqual(scored["classification"], "TRAP")
        self.assertGreaterEqual(scored["momentum"], 60)
        self.assertGreaterEqual(scored["liquidity_risk"], 60)

    def test_momentum_with_depth(self):
        token = make_token(
            liquidity_usd=900_000.0, total_liquidity_usd=1_500_000.0,
            fdv_usd=5_000_000.0, volume_h24_usd=700_000.0,
            change_h1_pct=3.0, change_h6_pct=10.0, change_h24_pct=30.0,
            tx_h24_buys=2000, tx_h24_sells=1500,
        )
        mint = {"found": True, "mint_authority_active": False, "freeze_authority_active": False}
        scored = scoring.score_token(token, mint)
        self.assertEqual(scored["classification"], "MOMENTUM_WITH_DEPTH")
        self.assertLess(scored["liquidity_risk"], 40)

    def test_mint_authority_adds_risk(self):
        token = make_token()
        revoked = scoring.score_token(token, {"found": True, "mint_authority_active": False,
                                              "freeze_authority_active": False})
        active = scoring.score_token(token, {"found": True, "mint_authority_active": True,
                                             "freeze_authority_active": False})
        self.assertAlmostEqual(active["liquidity_risk"] - revoked["liquidity_risk"], 25.0, places=1)

    def test_zero_liquidity_is_max_risk(self):
        # Not moving + no liquidity -> AVOID. (A zero-liquidity token that IS
        # pumping classifies as TRAP instead; see test_trap_classification.)
        token = make_token(liquidity_usd=0.0, total_liquidity_usd=0.0,
                           change_h1_pct=-2.0, change_h6_pct=-8.0, change_h24_pct=-20.0,
                           tx_h24_buys=50, tx_h24_sells=200)
        scored = scoring.score_token(token, None)
        self.assertEqual(scored["liquidity_risk"], 100.0)
        self.assertEqual(scored["classification"], "AVOID")

    def test_scores_bounded(self):
        token = make_token(change_h24_pct=5000.0, change_h6_pct=-900.0)
        scored = scoring.score_token(token, None)
        self.assertTrue(0 <= scored["momentum"] <= 100)
        self.assertTrue(0 <= scored["liquidity_risk"] <= 100)

    def test_reasons_carry_figures(self):
        scored = scoring.score_token(make_token(), {"found": True, "mint_authority_active": False,
                                                    "freeze_authority_active": False})
        joined = " ".join(scored["risk_reasons"] + scored["momentum_reasons"])
        self.assertIn("$", joined)
        self.assertIn("mint authority revoked", joined)


if __name__ == "__main__":
    unittest.main()
