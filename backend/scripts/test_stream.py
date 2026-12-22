import httpx


BASE_URL = "http://127.0.0.1:8000"

profile = {
    "diet": "veg",
    "allergens": ["peanut"],
    "city": "Bengaluru",
    "budget": 500
}


with httpx.Client(timeout=120) as client:

    token_response = client.post(
        f"{BASE_URL}/api/eval/token",
        json=profile
    )

    token_response.raise_for_status()

    token = token_response.json()["token"]

    with client.stream(
        "POST",
        f"{BASE_URL}/api/agent/chat/stream",
        headers={
            "Authorization": f"Bearer {token}"
        },
        json={
            "message": (
                "Order something spicy under ₹300 "
                "that arrives within 30 minutes"
            )
        }
    ) as response:

        response.raise_for_status()

        for line in response.iter_lines():

            if line:
                print(line, flush=True)