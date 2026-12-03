import re
import unittest

from radar import briefs, demo_data, scoring
from radar.config import load_config
from radar.agent import RadarAgent


class TestBriefs(unittest.TestCase):
    def _scored_demo(self):
        agent = RadarAgent(load_config(demo=True))
        return agent.scan()

    def test_every_figure_line_cites_a_source(self):
        for scored in self._scored_demo():
            text = briefs.token_brief(scored, "DEMO DATA (offline fixtures — not live)")
            for line in text.splitlines():
                if re.search(r"\$\d", line) and line.strip().startswith("-"):
                    self.assertIn("[", line, f"uncited figure line: {line}")
                    self.assertTrue("CoinGecko" in line or "Solana RPC" in line or "Demo fixture" in line, line)

    def test_demo_mode_is_watermarked(self):
        scored = self._scored_demo()
        text = briefs.token_brief(scored[0], "DEMO DATA (offline fixtures — not live)")
        self.assertIn("DEMO", text)
        digest = briefs.daily_digest(scored, "DEMO DATA (offline fixtures — not live)")
        self.assertIn("DEMO", digest)

    def test_demo_dataset_scores_all_classes_sanely(self):
        scored = self._scored_demo()
        by_symbol = {t["token_symbol"]: t for t in scored}
        self.assertEqual(by_symbol["TRAP"]["classification"], "TRAP")
        self.assertEqual(by_symbol["DEPTH"]["classification"], "MOMENTUM_WITH_DEPTH")
        for t in scored:
            self.assertTrue(0 <= t["momentum"] <= 100)
            self.assertTrue(0 <= t["liquidity_risk"] <= 100)

    def test_brief_has_disclaimer_and_attribution(self):
        scored = scoring.score_token(dict(demo_data.DEMO_TOKENS[0]), demo_data.DEMO_TOKENS[0]["_mint"])
        text = briefs.token_brief(scored, "DEMO")
        self.assertIn("not financial advice", text)
        self.assertIn("CoinGecko", text)
        self.assertIn("Solscan", text)


if __name__ == "__main__":
    unittest.main()
