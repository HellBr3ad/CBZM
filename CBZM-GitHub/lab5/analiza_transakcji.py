"""Analiza publicznej transakcji Bitcoin za pomocą API mempool.space."""

import argparse
import re
from decimal import Decimal

import requests


API = {
    "mainnet": "https://mempool.space/api",
    "signet": "https://mempool.space/signet/api",
    "testnet4": "https://mempool.space/testnet4/api",
}
SAT_PER_BTC = 100_000_000
SCRIPT_TYPES = {
    "p2pk": "P2PK",
    "p2pkh": "P2PKH",
    "p2sh": "P2SH",
    "v0_p2wpkh": "P2WPKH",
    "v0_p2wsh": "P2WSH",
    "v1_p2tr": "P2TR",
    "op_return": "OP_RETURN",
}


def get(session, url):
    response = session.get(url, timeout=15)
    response.raise_for_status()
    return response


def script_details(output):
    api_type = output["scriptpubkey_type"]
    address = output.get("scriptpubkey_address") or "brak adresu w API"
    return f"{SCRIPT_TYPES.get(api_type, api_type)}, {address}, {output['value']} sat"


def format_analysis(tx, tip_height, network):
    inputs = tx["vin"]
    outputs = tx["vout"]
    is_coinbase = len(inputs) == 1 and inputs[0]["is_coinbase"]
    total_out = sum(output["value"] for output in outputs)
    weight = tx["weight"]
    vsize = (weight + 3) // 4
    status = tx["status"]
    height = status["block_height"] if status["confirmed"] else None
    confirmations = tip_height - height + 1 if height is not None else 0
    if height is not None and confirmations < 1:
        raise ValueError("Niespójna wysokość łańcucha w API. Ponów zapytanie.")

    lines = [
        f"Sieć: {network}",
        f"TXID: {tx['txid']}",
        f"Wejścia ({len(inputs)}):",
    ]
    if is_coinbase:
        lines.append("  [0] coinbase (brak poprzedniego wyjścia)")
    else:
        for index, tx_input in enumerate(inputs):
            prevout = tx_input["prevout"]
            if prevout is None:
                raise ValueError(f"Brak danych poprzedniego wyjścia dla wejścia {index}.")
            outpoint = f"{tx_input['txid']}:{tx_input['vout']}"
            lines.append(f"  [{index}] {outpoint} | {script_details(prevout)}")

    lines.append(f"Wyjścia ({len(outputs)}):")
    for index, output in enumerate(outputs):
        lines.append(f"  [{index}] {script_details(output)}")

    lines.append(f"Suma wyjść: {total_out} sat ({Decimal(total_out) / SAT_PER_BTC:.8f} BTC)")
    if is_coinbase:
        lines.append("Suma wejść i opłata: nie dotyczy transakcji coinbase.")
    else:
        total_in = sum(tx_input["prevout"]["value"] for tx_input in inputs)
        fee = total_in - total_out
        lines.append(f"Suma wejść: {total_in} sat ({Decimal(total_in) / SAT_PER_BTC:.8f} BTC)")
        lines.append(f"Opłata: {fee} sat ({Decimal(fee) / vsize:.3f} sat/vB)")

    lines.extend([
        f"Waga: {weight} WU | Rozmiar wirtualny: {vsize} vB",
        f"Blok transakcji: {height if height is not None else 'oczekuje na potwierdzenie'}",
        f"Wysokość końca łańcucha: {tip_height}",
        f"Potwierdzenia: {confirmations}",
    ])
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("txid", help="64-znakowy identyfikator transakcji")
    parser.add_argument("--network", choices=API, default="mainnet", help="domyślnie mainnet")
    args = parser.parse_args()
    if not re.fullmatch(r"[0-9a-fA-F]{64}", args.txid):
        parser.error("TXID musi zawierać 64 znaki szesnastkowe.")

    base = API[args.network]
    try:
        with requests.Session() as session:
            tx = get(session, f"{base}/tx/{args.txid.lower()}").json()
            tip_height = int(get(session, f"{base}/blocks/tip/height").text)
        print(format_analysis(tx, tip_height, args.network))
    except requests.HTTPError as error:
        code = error.response.status_code
        parser.exit(1, f"Błąd HTTP {code} z API mempool.space (sieć: {args.network}).\n")
    except (requests.RequestException, ValueError, KeyError, TypeError) as error:
        parser.exit(1, f"Nie udało się przeanalizować transakcji: {error}\n")


if __name__ == "__main__":
    main()
