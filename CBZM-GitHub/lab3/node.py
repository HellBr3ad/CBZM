"""Lokalny interfejs REST dla blockchaina."""

from argparse import ArgumentParser
from hmac import compare_digest
from os import getenv
from threading import Lock
from uuid import uuid4

from flask import Flask, jsonify, request

from blockchain import Blockchain

REQUIRED = {"sender", "recipient", "amount"}
MAX_AMOUNT = 1_000_000


def create_app(api_key=None, difficulty=4):
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 16 * 1024
    blockchain = Blockchain(difficulty)
    app.extensions["blockchain"] = blockchain
    miner = uuid4().hex
    lock = Lock()
    expected_key = api_key.encode("utf-8") if api_key else None

    @app.errorhandler(413)
    def oversized_request(_error):
        return jsonify(error="Treść żądania przekracza 16 KiB."), 413

    @app.get("/chain")
    def full_chain():
        with lock:
            return jsonify(chain=blockchain.chain, length=len(blockchain.chain))

    @app.post("/transactions/new")
    def new_transaction():
        body = request.get_json(silent=True)
        if not isinstance(body, dict):
            return jsonify(error="Treść musi być poprawnym obiektem JSON."), 400
        if REQUIRED - body.keys():
            return jsonify(error="Wymagane pola: sender, recipient, amount."), 400
        if body.keys() - REQUIRED:
            return jsonify(error="Żądanie zawiera nieoczekiwane pola."), 400
        amount = body["amount"]
        if type(amount) in (int, float) and amount > MAX_AMOUNT:
            return jsonify(error="Kwota przekracza limit 1 000 000."), 400
        with lock:
            try:
                index = blockchain.new_transaction(body["sender"], body["recipient"], amount)
            except ValueError as error:
                return jsonify(error=str(error)), 400
        return jsonify(message=f"Transakcja zostanie dodana do bloku {index}", index=index), 201

    @app.post("/mine")
    def mine():
        provided = request.headers.get("X-API-Key", "").encode("utf-8")
        if expected_key is not None and not compare_digest(provided, expected_key):
            return jsonify(error="Brak lub błędny klucz API."), 401
        with lock:
            block = blockchain.mine(miner)
            return jsonify(message="Wydobyto nowy blok", block=block, hash=blockchain.hash(block))

    @app.get("/transactions/pending")
    def pending():
        with lock:
            return jsonify(transactions=blockchain.current_transactions,
                           count=len(blockchain.current_transactions))

    @app.get("/block/<int:index>")
    def get_block(index):
        with lock:
            if not 1 <= index <= len(blockchain.chain):
                return jsonify(error="Blok nie istnieje."), 404
            block = blockchain.chain[index - 1]
            return jsonify(block=block, hash=blockchain.hash(block))

    return app


if __name__ == "__main__":
    parser = ArgumentParser()
    parser.add_argument("-p", "--port", default=5000, type=int)
    args = parser.parse_args()
    create_app(api_key=getenv("BLOCKCHAIN_API_KEY")).run(
        host="127.0.0.1", port=args.port, debug=False
    )

