"""Uruchamianie doświadczeń na trzech lokalnych, świeżych węzłach."""

import json
from pathlib import Path
from time import perf_counter

import requests

from consensus import Blockchain

NODES = [f"http://127.0.0.1:{port}" for port in (5000, 5001, 5002)]


def call(session, address, method, path, status=200, **kwargs):
    response = session.request(method, f"{address}/{path}", timeout=15, **kwargs)
    if response.status_code != status:
        raise RuntimeError(f"{method} {address}/{path}: {response.status_code}, {response.text}")
    return response.json()


def run_network(key):
    with requests.Session() as session:
        session.trust_env = False
        session.headers["X-API-Key"] = key
        a, b, c = NODES

        def get(address, path):
            return call(session, address, "GET", path)

        def post(address, path, status=200, **kwargs):
            return call(session, address, "POST", path, status, **kwargs)

        assert all(get(node, "chain")["length"] == 1 for node in NODES), "Zrestartuj węzły."
        for node in NODES:
            peers = [other for other in NODES if other != node]
            result = post(node, "nodes/register", 201, json={"nodes": peers})
            assert result["total_nodes"] == peers
        post(a, "mine")
        owner = post(a, "mine")["block"]["transactions"][0]["recipient"]
        assert post(b, "nodes/resolve")["replaced"]
        assert post(c, "nodes/resolve")["replaced"]

        def tx(node, recipient, amount):
            post(node, "transactions/new", 201,
                 json={"sender": owner, "recipient": recipient, "amount": amount})

        for recipient, amount in (("Bob", 0.25), ("Carol", 0.75), ("Eve", 0.1)):
            tx(a, recipient, amount)
        for recipient, amount in (("Dave", 1.4), ("Eve", 0.1)):
            tx(b, recipient, amount)
        post(a, "mine")
        post(b, "mine")
        post(b, "mine")
        before = [get(node, "chain") for node in NODES]
        assert [x["length"] for x in before] == [4, 5, 3]

        resolution = []
        for node in NODES:
            start = perf_counter()
            result = post(node, "nodes/resolve")
            resolution.append({"node": node, "seconds": perf_counter() - start,
                               "replaced": result["replaced"], "length": result["length"]})
        after = [get(node, "chain") for node in NODES]
        pending = [get(node, "transactions/pending") for node in NODES]
        assert [result["replaced"] for result in resolution] == [True, False, True]
        assert all(snapshot["chain"] == before[1]["chain"] for snapshot in after)
        assert pending[0]["transactions"] == [{"sender": owner, "recipient": "Bob", "amount": 0.25}]
        assert pending[1]["count"] == pending[2]["count"] == 0
        assert Blockchain().valid_chain(after[0]["chain"])
        return dict(before=before, after=after, pending=pending, resolution=resolution)


if __name__ == "__main__":
    from argparse import ArgumentParser

    parser = ArgumentParser()
    parser.add_argument("--key", default="")
    args = parser.parse_args()
    evidence = run_network(args.key)
    Path("wyniki-lab4.json").write_text(json.dumps(evidence, indent=2, ensure_ascii=False) + "\n",
                                       encoding="utf-8")
    print("Port | Przed | Po | Zastąpiono | Pula | Czas [s]")
    for i, result in enumerate(evidence["resolution"]):
        print(f"{5000 + i} | {evidence['before'][i]['length']} | {result['length']} | "
              f"{result['replaced']} | {evidence['pending'][i]['count']} | {result['seconds']:.6f}")

