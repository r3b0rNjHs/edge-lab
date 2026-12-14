"""Firma de acciones de Hyperliquid (órdenes y cancelaciones), igual que el SDK oficial.

Una acción se serializa con msgpack, se le añade el nonce (y la marca de "sin subcuenta") y su keccak es el
`connectionId` de un mensaje EIP-712 "Agent" que firma la clave de la cartera de API. Esa cartera de API solo
puede operar: Hyperliquid no le permite retirar fondos.
"""

from __future__ import annotations

from decimal import Decimal

import msgpack
from eth_account import Account
from eth_account.messages import encode_typed_data
from eth_utils import keccak, to_hex


def float_to_wire(x: float) -> str:
    """Número como lo espera la API: como mucho 8 decimales, sin ceros sobrantes ni notación científica."""
    rounded = f"{x:.8f}"
    if abs(float(rounded) - x) >= 1e-12:
        raise ValueError(f"float_to_wire: redondeo demasiado grande para {x}")
    if rounded == "-0.00000000":
        rounded = "0.00000000"
    return format(Decimal(rounded).normalize(), "f")


def action_hash(action: dict, nonce: int, vault_address: str | None = None) -> bytes:
    data = msgpack.packb(action)
    data += nonce.to_bytes(8, "big")
    if vault_address is None:
        data += b"\x00"
    else:
        data += b"\x01" + bytes.fromhex(vault_address[2:] if vault_address.startswith("0x") else vault_address)
    return keccak(data)


def l1_payload(connection_id: bytes, mainnet: bool) -> dict:
    return {
        "domain": {"chainId": 1337, "name": "Exchange", "verifyingContract": "0x" + "0" * 40, "version": "1"},
        "types": {
            "Agent": [{"name": "source", "type": "string"}, {"name": "connectionId", "type": "bytes32"}],
            "EIP712Domain": [{"name": "name", "type": "string"}, {"name": "version", "type": "string"},
                             {"name": "chainId", "type": "uint256"}, {"name": "verifyingContract", "type": "address"}],
        },
        "primaryType": "Agent",
        "message": {"source": "a" if mainnet else "b", "connectionId": connection_id},
    }


def sign_action(key: str, action: dict, nonce: int, mainnet: bool = True) -> dict:
    payload = l1_payload(action_hash(action, nonce), mainnet)
    signed = Account.from_key(key).sign_message(encode_typed_data(full_message=payload))
    return {"r": to_hex(signed.r), "s": to_hex(signed.s), "v": signed.v}


def recover_signer(action: dict, nonce: int, sig: dict, mainnet: bool = True) -> str:
    payload = l1_payload(action_hash(action, nonce), mainnet)
    return Account.recover_message(encode_typed_data(full_message=payload),
                                   vrs=(sig["v"], int(sig["r"], 16), int(sig["s"], 16)))


def order_action(asset: int, is_buy: bool, px: str, sz: str, reduce_only: bool = False, tif: str = "Ioc") -> dict:
    """Orden límite (por defecto IOC: se ejecuta al momento lo que se pueda y el resto se cancela)."""
    return {"type": "order",
            "orders": [{"a": asset, "b": is_buy, "p": px, "s": sz, "r": reduce_only, "t": {"limit": {"tif": tif}}}],
            "grouping": "na"}
