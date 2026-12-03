"""Read-only Solana JSON-RPC checks.

The agent never signs or sends transactions. It reads:
  - getAccountInfo on a mint: mint authority / freeze authority / supply / decimals
    (SPL mint layout: 82 bytes; COption tags at offsets 0 and 46).
  - getTokenAccountsByOwner: a wallet's token holdings for the watchlist check.
  - getBalance: SOL balance for context.

Multiple public RPC endpoints are tried in order; the first that answers wins.
"""
from __future__ import annotations

import base64
import json
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

TOKEN_PROGRAM = "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA"
TOKEN_2022_PROGRAM = "TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPxuEb"

_B58_ALPHABET = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"


def b58encode(raw: bytes) -> str:
    n = int.from_bytes(raw, "big")
    out = ""
    while n > 0:
        n, rem = divmod(n, 58)
        out = _B58_ALPHABET[rem] + out
    leading = len(raw) - len(raw.lstrip(b"\x00"))
    return "1" * leading + out


def parse_mint_account(raw: bytes) -> dict:
    """Parse an SPL mint account (82-byte layout)."""
    if len(raw) < 82:
        raise ValueError(f"mint account too short: {len(raw)} bytes")
    mint_tag = int.from_bytes(raw[0:4], "little")
    freeze_tag = int.from_bytes(raw[46:50], "little")
    return {
        "mint_authority_active": mint_tag == 1,
        "mint_authority": b58encode(raw[4:36]) if mint_tag == 1 else None,
        "supply_raw": int.from_bytes(raw[36:44], "little"),
        "decimals": raw[44],
        "is_initialized": raw[45] == 1,
        "freeze_authority_active": freeze_tag == 1,
        "freeze_authority": b58encode(raw[50:82]) if freeze_tag == 1 else None,
    }


class SolanaRPC:
    def __init__(self, urls: list[str]):
        self.urls = urls

    def call(self, method: str, params: list):
        body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
        errors = []
        for url in self.urls:
            for attempt in range(2):
                req = urllib.request.Request(
                    url, data=body,
                    headers={"Content-Type": "application/json",
                             "User-Agent": "long-tail-liquidity-radar/1.0"},
                )
                try:
                    with urllib.request.urlopen(req, timeout=25) as resp:
                        payload = json.loads(resp.read().decode())
                    if "error" in payload:
                        errors.append(f"{url}: {payload['error']}")
                        break
                    return payload.get("result"), url
                except Exception as exc:  # URLError, timeouts, RemoteDisconnected, bad JSON...
                    errors.append(f"{url}: {exc}")
                    if attempt == 0:
                        time.sleep(2)
        raise RuntimeError(f"all Solana RPC endpoints failed for {method}: {'; '.join(errors)}")

    def mint_info(self, mint_address: str) -> dict:
        result, url = self.call("getAccountInfo", [mint_address, {"encoding": "base64"}])
        fetched = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        if not result or not result.get("value"):
            return {"found": False, "_fetched_at": fetched, "_source": f"Solana RPC getAccountInfo via {url}"}
        value = result["value"]
        raw = base64.b64decode(value["data"][0])
        try:
            info = parse_mint_account(raw)
        except ValueError as exc:
            return {"found": True, "parse_error": str(exc), "owner_program": value.get("owner", ""),
                    "_fetched_at": fetched, "_source": f"Solana RPC getAccountInfo via {url}"}
        info.update({
            "found": True,
            "owner_program": value.get("owner", ""),
            "is_token_2022": value.get("owner") == TOKEN_2022_PROGRAM,
            "lamports": value.get("lamports", 0),
            "_fetched_at": fetched,
            "_source": f"Solana RPC getAccountInfo via {url}",
        })
        decimals = info["decimals"]
        info["supply_ui"] = info["supply_raw"] / (10 ** decimals) if decimals else float(info["supply_raw"])
        return info

    def wallet_holdings(self, wallet: str) -> list[dict]:
        """Read-only: list non-zero SPL token balances for a wallet."""
        holdings = []
        for program in (TOKEN_PROGRAM, TOKEN_2022_PROGRAM):
            result, _url = self.call(
                "getTokenAccountsByOwner",
                [wallet, {"programId": program}, {"encoding": "jsonParsed"}],
            )
            for entry in (result or {}).get("value", []):
                parsed = entry.get("account", {}).get("data", {}).get("parsed", {}).get("info", {})
                amount = parsed.get("tokenAmount", {})
                ui = amount.get("uiAmount")
                if ui and ui > 0:
                    holdings.append({
                        "mint": parsed.get("mint", ""),
                        "amount_ui": ui,
                        "decimals": amount.get("decimals", 0),
                        "token_account": entry.get("pubkey", ""),
                    })
        return holdings

    def sol_balance(self, wallet: str) -> float:
        result, _url = self.call("getBalance", [wallet])
        return (result or {}).get("value", 0) / 1e9
