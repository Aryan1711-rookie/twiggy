import json


def encode_sse(event, data):

    return (
        f"event: {event}\n"
        f"data: {json.dumps(data, ensure_ascii=False, default=str)}\n\n"
    )


def summarize_tool_result(name, result):

    if not result["ok"]:

        return {
            "ok": False,
            "error": result["error"]
        }

    data = result["data"]

    if name == "search_restaurants":

        return {
            "ok": True,
            "matched_restaurants": data["matched_restaurants"],
            "matched_dishes": data["matched_dishes"]
        }

    if name == "get_menu":

        return {
            "ok": True,
            "restaurant": data["restaurant"]["name"],
            "dish_count": len(data["dishes"])
        }

    if name in {"view_cart", "add_to_cart"}:

        return {
            "ok": True,
            "item_count": len(data["items"]),
            "total_amount": data["total_amount"]
        }

    if name == "preview_order":

        return {
            "ok": True,
            "total_amount": data["cart"]["total_amount"],
            "expires_at": data["expires_at"],
            "requires_additional_confirmation":
                data["requires_additional_confirmation"]
        }

    if name in {
        "place_order",
        "track_order",
        "cancel_order"
    }:

        return {
            "ok": True,
            "order_id": data["order_id"],
            "status": data["status"]
        }

    return {"ok": True}