import unittest

from radar.solana_rpc import b58encode, parse_mint_account


def build_mint(mint_active: bool, freeze_active: bool, supply: int = 1_000_000, decimals: int = 6) -> bytes:
    raw = bytearray(82)
    raw[0:4] = (1 if mint_active else 0).to_bytes(4, "little")
    raw[4:36] = b"\x07" * 32
    raw[36:44] = supply.to_bytes(8, "little")
    raw[44] = decimals
    raw[45] = 1
    raw[46:50] = (1 if freeze_active else 0).to_bytes(4, "little")
    raw[50:82] = b"\x09" * 32
    return bytes(raw)


class TestMintParsing(unittest.TestCase):
    def test_active_authorities(self):
        info = parse_mint_account(build_mint(True, True, supply=42_000_000, decimals=6))
        self.assertTrue(info["mint_authority_active"])
        self.assertTrue(info["freeze_authority_active"])
        self.assertEqual(info["supply_raw"], 42_000_000)
        self.assertEqual(info["decimals"], 6)
        self.assertIsNotNone(info["mint_authority"])

    def test_revoked_authorities(self):
        info = parse_mint_account(build_mint(False, False))
        self.assertFalse(info["mint_authority_active"])
        self.assertFalse(info["freeze_authority_active"])
        self.assertIsNone(info["mint_authority"])
        self.assertIsNone(info["freeze_authority"])

    def test_short_account_rejected(self):
        with self.assertRaises(ValueError):
            parse_mint_account(b"\x00" * 40)

    def test_b58encode_known_value(self):
        # 32 zero bytes encode to the System Program address
        self.assertEqual(b58encode(b"\x00" * 32), "11111111111111111111111111111111")
        self.assertEqual(b58encode(b"\x00\x00\x01"), "112")


if __name__ == "__main__":
    unittest.main()
