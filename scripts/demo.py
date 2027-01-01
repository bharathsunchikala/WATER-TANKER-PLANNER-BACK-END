"""Run against the local API. Optionally keep the session consuming automatically."""

import argparse
import time
from uuid import uuid4

import httpx


def walkthrough(client, steps=0, interval=2):
    def call(method, path, **kwargs):
        response = client.request(method, path, **kwargs)
        response.raise_for_status()
        return response.json()

    assert call("GET", "health")["ok"]
    tokens = call("POST", "demo/session")
    client.headers["Authorization"] = "Bearer " + tokens["session_token"]
    supplier = {"X-Supplier-Token": tokens["supplier_token"]}
    offer = call("POST", "recommendations")
    assert offer["decision"] == "offer" and offer["suppliers"][0]["name"] == "Supplier A"
    assert offer["forecast"]["hours_to_reserve"] == 8
    # Explicit confirmation for this scripted demo only. No text or speech input.
    order = call(
        "POST",
        "bookings",
        headers={"Idempotency-Key": uuid4().hex},
        json={"quote_id": offer["recommended_quote_id"], "confirmed": True},
    )
    path = "bookings/" + order["booking_id"]
    call("PATCH", path + "/status", json={"status": "accepted"}, headers=supplier)
    call("POST", "simulator/update", json={"scenario": "tanker_delivery"}, headers=supplier)
    assert call("GET", path)["status"] == "delivered"
    assert call("GET", "analytics")["expenditure_paise"] == 150000
    assert call("GET", "home")["available_litres"] == 10000
    print("Supplier A delivered. Balance 10,000 L. Spent 150,000 paise.")
    for _ in range(steps):
        time.sleep(interval)
        update = call("POST", "simulator/update", json={"scenario": "consume"})
        home = update["home"]
        print(home["forecast"]["simulated_at"], home["available_litres"], "L")
        if home["available_litres"] == 0:
            break


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--steps", type=int, default=0, choices=range(25))
    parser.add_argument("--interval", type=float, default=2)
    args = parser.parse_args()
    with httpx.Client(base_url="http://127.0.0.1:8000/api/v1/", timeout=15, trust_env=False) as client:
        walkthrough(client, args.steps, args.interval)
