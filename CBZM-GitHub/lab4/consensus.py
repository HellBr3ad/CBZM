"""Rozstrzyganie forków dla lokalnej sieci laboratoryjnej."""

import json
from threading import RLock
from urllib.parse import urlsplit

import requests

from blockchain import Blockchain as BaseBlockchain

MAX_RESPONSE_BYTES = 2 * 1024 * 1024
MAX_AMOUNT = 1_000_000
TX_FIELDS = {"sender", "recipient", "amount"}


def fetch_peer_chain(peer):
    with requests.Session() as session:
        session.trust_env = False
        with session.get(f"{peer}/chain", timeout=(2, 5), stream=True,
                         allow_redirects=False) as response:
            if response.status_code != 200:
                return None
            raw = bytearray()
            for chunk in response.iter_content(chunk_size=8192):
                raw.extend(chunk)
                if len(raw) > MAX_RESPONSE_BYTES:
                    return None
    data = json.loads(raw)
    return data.get("chain") if isinstance(data, dict) else None


class Blockchain(BaseBlockchain):
    def __init__(self, difficulty=4, own_port=None):
        super().__init__(difficulty)
        self.own_port = own_port
        self.nodes = set()
        self.lock = RLock()

    def register_nodes(self, addresses):
        if not isinstance(addresses, list) or not addresses or len(addresses) > 16:
            raise ValueError("Pole nodes musi zawierać od 1 do 16 adresów.")
        peers = {self.normalize_peer(address) for address in addresses}
        with self.lock:
            if len(self.nodes | peers) > 16:
                raise ValueError("Można zarejestrować maksymalnie 16 sąsiadów.")
            self.nodes.update(peers)
            return sorted(self.nodes)

    def register_node(self, address):
        return self.register_nodes([address])

    def normalize_peer(self, address):
        if not isinstance(address, str):
            raise ValueError("Adres węzła musi być napisem.")
        try:
            url = urlsplit(address.strip())
            port = url.port
            if (url.scheme != "http" or url.hostname not in ("127.0.0.1", "localhost")
                or port is None or port == 0 or port == self.own_port
                or url.path not in ("", "/") or url.query or url.fragment
                or url.username is not None or url.password is not None):
                raise ValueError
        except ValueError:
            raise ValueError("Podaj adres innego lokalnego węzła: http://127.0.0.1:PORT.") from None
        return f"http://127.0.0.1:{port}"

    def valid_chain(self, chain):
        if not isinstance(chain, list) or not super().valid_chain(chain):
            return False
        ledger = BaseBlockchain(self.difficulty)
        try:
            for block in chain[1:]:
                transactions = block["transactions"]
                reward = transactions[0]
                if (not isinstance(transactions, list) or set(reward) != TX_FIELDS
                    or reward["sender"] != "0" or type(reward["amount"]) is not int
                    or reward["amount"] != 1
                    or not isinstance(reward["recipient"], str)
                    or not reward["recipient"].strip()
                    or reward["recipient"] in ("0",)
                    or reward["recipient"] != reward["recipient"].strip()):
                    return False
                for tx in transactions[1:]:
                    if not self.enqueue_checked(ledger, tx):
                        return False
                ledger.chain.append(block)
                ledger.current_transactions.clear()
        except (IndexError, KeyError, TypeError, ValueError, ArithmeticError, RecursionError):
            return False
        return True

    @staticmethod
    def enqueue_checked(ledger, tx):
        if not isinstance(tx, dict) or set(tx) != TX_FIELDS:
            return False
        sender, recipient, amount = (tx[k] for k in ("sender", "recipient", "amount"))
        if any(not isinstance(value, str) or value.strip() != value
               for value in (sender, recipient)):
            return False
        if type(amount) not in (int, float) or amount > MAX_AMOUNT:
            return False
        try:
            ledger.new_transaction(sender, recipient, amount)
        except (ValueError, ArithmeticError):
            return False
        return True

    def resolve_conflicts(self, fetch_chain=fetch_peer_chain):
        with self.lock:
            peers = sorted(self.nodes)
            minimum = len(self.chain)
        candidate = None
        for peer in peers:
            try:
                chain = fetch_chain(peer)
                if isinstance(chain, list) and len(chain) > minimum and self.valid_chain(chain):
                    candidate, minimum = chain, len(chain)
            except (requests.RequestException, ValueError, TypeError, RecursionError):
                continue
        with self.lock:
            if candidate is None or len(candidate) <= len(self.chain):
                return False
            self.adopt_chain(candidate)
            return True

    def adopt_chain(self, candidate):
        confirmed = {self.serialize(tx) for block in candidate[1:]
                     for tx in block["transactions"] if tx["sender"] != "0"}
        orphaned = [tx for block in self.chain[1:]
                    for tx in block["transactions"] if tx["sender"] != "0"]
        pending = [*orphaned, *self.current_transactions]
        self.chain = candidate
        self.current_transactions = []
        seen = set(confirmed)
        for tx in pending:
            key = self.serialize(tx)
            if key not in seen and self.enqueue_checked(self, tx):
                seen.add(key)

