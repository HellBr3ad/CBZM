"""Testy kontraktu Flask i porównanie walidacji przed i po zmianie."""

import unittest

from flask import Flask, jsonify, request

from blockchain import Blockchain
from node import create_app

SENDER = "funded"
KEY = "cbzm-local-demo"
VALID = {"sender": SENDER, "recipient": "Eve", "amount": 1}
CASES = [
    ("Brak pola", {"sender": SENDER, "recipient": "Eve"}, 400),
    ("Kwota ujemna", dict(VALID, amount=-100), 500),
    ("Kwota tekstowa", dict(VALID, amount="abc"), 500),
    ("Bardzo duża kwota", dict(VALID, amount=1e50), 500),
    ("Ten sam adres", dict(VALID, recipient=SENDER), 500),
    ("Niepoprawny JSON", '{"sender":', 400),
    ("Dodatkowe pole", dict(VALID, note="test"), 201),
]


def funded_chain():
    chain = Blockchain(1)
    for _ in range(5):
        chain.mine(SENDER)
    return chain


def baseline_client():
    # Wyłącznie test_client. Model przykładu z instrukcji i walidacji z Lab 2.
    app = Flask(__name__)
    app.logger.disabled = True
    chain = funded_chain()

    @app.post("/transactions/new")
    def add():
        values = request.get_json(silent=True) or {}
        if not {"sender", "recipient", "amount"}.issubset(values):
            return jsonify(error="Brak wymaganych pól."), 400
        chain.new_transaction(values["sender"], values["recipient"], values["amount"])
        return jsonify(message="Dodano do puli."), 201

    return app.test_client()


class NodeTests(unittest.TestCase):
    def test_scenarios(self):
        app = create_app(KEY, difficulty=4)
        client = app.test_client()
        chain = app.extensions["blockchain"]
        self.assertEqual(client.get("/chain").json["length"], 1)
        self.assertEqual(client.get("/mine").status_code, 405)
        self.assertEqual(client.post("/mine").status_code, 401)
        self.assertEqual(client.post("/mine", headers={"X-API-Key": "wrong"}).status_code, 401)
        last_hash = chain.hash(chain.last_block)

        def mine():
            nonlocal last_hash
            result = client.post("/mine", headers={"X-API-Key": KEY})
            self.assertEqual(result.status_code, 200)
            result = result.json
            self.assertTrue(result["hash"].startswith("0000"))
            self.assertEqual(result["block"]["previous_hash"], last_hash)
            self.assertEqual(result["block"]["transactions"][0]["sender"], "0")
            last_hash = result["hash"]
            return result["block"]

        for iteration in range(1, 6):
            with self.subTest(iteration=iteration):
                miner = None
                for _ in range(3):
                    miner = mine()["transactions"][0]["recipient"]
                for recipient in ("Bob", "Carol", "Dave"):
                    response = client.post("/transactions/new", json={
                        "sender": miner, "recipient": recipient, "amount": 1,
                    })
                    self.assertEqual(response.status_code, 201)
                    self.assertEqual(response.json["index"], iteration * 4 + 1)
                self.assertEqual(client.get("/transactions/pending").json["count"], 3)
                expected = mine()
                self.assertEqual(client.get("/transactions/pending").json["count"], 0)
                data = client.get("/chain").json
                self.assertEqual(data["length"], iteration * 4 + 1)
                self.assertEqual(data["chain"][-1], expected)
                self.assertEqual([tx["recipient"] for tx in expected["transactions"][1:]],
                                 ["Bob", "Carol", "Dave"])
                self.assertTrue(chain.valid_chain(data["chain"]))
                self.assertEqual(client.get(f"/block/{expected['index']}").json["hash"], last_hash)
                self.assertEqual(client.get("/block/999999").status_code, 404)
                print(f"Iteracja {iteration} | długość {data['length']} | skrót bloku {last_hash}")

    def test_comparison(self):
        print("\nDane wejściowe | Przed | Po")
        for label, payload, expected in CASES:
            with self.subTest(case=label):
                before = baseline_client()
                app = create_app(difficulty=1)
                chain = app.extensions["blockchain"]
                chain.mine(SENDER)
                after = app.test_client()
                kwargs = ({"data": payload, "content_type": "application/json"}
                          if isinstance(payload, str) else {"json": payload})
                first = before.post("/transactions/new", **kwargs)
                second = after.post("/transactions/new", **kwargs)
                self.assertEqual(first.status_code, expected)
                self.assertEqual(second.status_code, 400)
                self.assertTrue(second.json["error"])
                self.assertFalse(chain.current_transactions)
                print(f"{label} | {first.status_code} | {second.status_code}")


if __name__ == "__main__":
    unittest.main(verbosity=2)

