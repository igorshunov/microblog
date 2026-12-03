"""Turn REST API payloads into compact, agent-friendly JSON (no _links, avatars, etc.)."""


def shape_post(item):
    return {
        "id": item["id"],
        "author": item["author"],
        "text": item["body"],
        "timestamp": item["timestamp"],
    }


def shape_user(item):
    data = {
        "username": item["username"],
        "about_me": item["about_me"],
        "last_seen": item["last_seen"],
        "post_count": item["post_count"],
        "follower_count": item["follower_count"],
        "following_count": item["following_count"],
    }
    for optional in ("email", "is_following"):
        if optional in item:
            data[optional] = item[optional]
    return data


def shape_message(item):
    return {
        "id": item["id"],
        "from": item["sender"],
        "to": item["recipient"],
        "text": item["body"],
        "timestamp": item["timestamp"],
    }


def shape_page(payload, shape_item):
    """A paginated collection: items plus what is needed to ask for the next page."""
    meta = payload["_meta"]
    return {
        "items": [shape_item(item) for item in payload["items"]],
        "page": meta["page"],
        "total_pages": meta["total_pages"],
        "total_items": meta["total_items"],
        "has_next_page": payload["_links"]["next"] is not None,
    }
