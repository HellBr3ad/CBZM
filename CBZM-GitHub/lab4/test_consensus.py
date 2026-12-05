"""Lokalne testy regresji reguł wyboru i walidacji."""

import unittest
from copy import deepcopy
from unittest.mock import patch

from consensus import Blockchain, fetch_peer_chain

PEER = "http://127.0.0.1:5001"


def candidate(difficulty=4):
    chain = Blockchain(difficulty)
    for _ in range(5):
        chain.mine("miner")
    return chain


class ConsensusTests(unittest.TestCase):
    def setUp(self):
        self.local = Blockchain(4, own_port=5000)
        self.local.mine("local")
        self.local.register_node(PEER)

    def test_valid_longer_chain(self):
        peer = candidate()
        self.assertTrue(self.local.resolve_conflicts(lambda _: peer.chain))
        self.assertEqual(self.local.chain, peer.chain)
        self.assertFalse(self.local.resolve_conflicts(lambda _: peer.chain))

    def test_invalid_integrity_on_longer_candidate(self):
        fixture = deepcopy(candidate().chain)
        fixture[1]["transactions"][0]["amount"] = 1000
        self.assertGreater(len(fixture), len(self.local.chain))
        self.assertFalse(self.local.valid_chain(fixture))
        self.assertFalse(self.local.resolve_conflicts(lambda _: fixture))

    def test_peer_length_is_ignored(self):
        payload = b'{"chain":[{"index":1}],"length":999}'
        with patch("consensus.requests.Session") as session:
            response = session.return_value.__enter__.return_value.get.return_value.__enter__.return_value
            response.status_code = 200
            response.iter_content.return_value = [payload]
            self.assertEqual(len(fetch_peer_chain(PEER)), 1)
            self.assertFalse(self.local.resolve_conflicts(fetch_peer_chain))

    def test_lower_difficulty_rejected(self):
        peer = candidate(2)
        while all(peer.hash(block).startswith("0000") for block in peer.chain[1:]):
            peer.mine("miner")
        self.assertTrue(peer.valid_chain(peer.chain))
        self.assertFalse(self.local.resolve_conflicts(lambda _: peer.chain))

    def test_invalid_genesis_rejected(self):
        fixture = deepcopy(candidate().chain)
        fixture[0]["timestamp"] = 1
        self.assertFalse(self.local.resolve_conflicts(lambda _: fixture))

    def test_peer_registration_is_atomic(self):
        with self.assertRaises(ValueError):
            self.local.register_nodes(["http://127.0.0.1:5002", "invalid address"])
        self.assertEqual(self.local.nodes, {PEER})


if __name__ == "__main__":
    unittest.main(verbosity=2)

