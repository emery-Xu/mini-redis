hash_store: dict[str, dict[str, str]] = {}


def handle_hset(args: list) -> int:
    if len(args) < 3 or len(args) % 2 == 0:
        raise ValueError("ERR wrong number of arguments for 'HSET' command")
    key = args[0]
    pairs = args[1:]
    h = hash_store.setdefault(key, {})
    added = 0
    for i in range(0, len(pairs), 2):
        field, value = pairs[i], pairs[i + 1]
        if field not in h:
            added += 1
        h[field] = value
    return added


def handle_hget(args: list) -> str | None:
    if len(args) < 2:
        raise ValueError("ERR wrong number of arguments for 'HGET' command")
    key, field = args[0], args[1]
    h = hash_store.get(key)
    if not h:
        return None
    return h.get(field, None)


def handle_hdel(args: list) -> int:
    if len(args) < 2:
        raise ValueError("ERR wrong number of arguments for 'HDEL' command")
    key = args[0]
    h = hash_store.get(key)
    if not h:
        return 0
    count = 0
    for field in args[1:]:
        if field in h:
            del h[field]
            count += 1
    return count


def handle_hgetall(args: list) -> list[str]:
    if len(args) < 1:
        raise ValueError("ERR wrong number of arguments for 'HGETALL' command")
    h = hash_store.get(args[0], {})
    result = []
    for field, value in h.items():
        result.append(field)
        result.append(value)
    return result


def handle_hlen(args: list) -> int:
    if len(args) < 1:
        raise ValueError("ERR wrong number of arguments for 'HLEN' command")
    h = hash_store.get(args[0], {})
    return len(h)


def handle_hexists(args: list) -> int:
    if len(args) < 2:
        raise ValueError("ERR wrong number of arguments for 'HEXISTS' command")
    h = hash_store.get(args[0], {})
    return 1 if args[1] in h else 0


HASH_COMMANDS = {
    'HSET': handle_hset,
    'HGET': handle_hget,
    'HDEL': handle_hdel,
    'HGETALL': handle_hgetall,
    'HLEN': handle_hlen,
    'HEXISTS': handle_hexists,
}
