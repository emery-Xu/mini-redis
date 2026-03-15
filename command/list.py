from collections import deque

list_store = {}

def handle_lpush(args: list) -> int:
    if len(args) < 2:
        raise ValueError("ERR wrong number of arguments for 'LPUSH' command")
    key = args[0]
    values = args[1:]
    lst = list_store.setdefault(key, deque())
    for value in values:
        lst.appendleft(value)
    return len(lst)

def handle_rpush(args: list) -> int:
    if len(args) < 2:
        raise ValueError("ERR wrong number of arguments for 'RPUSH' command")
    key = args[0]
    values = args[1:]
    lst = list_store.setdefault(key, deque())
    for value in values:
        lst.append(value)
    return len(lst)

def handle_lpop(args: list) -> str | None:
    if len(args) < 1:
        raise ValueError("ERR wrong number of arguments for 'LPOP' command")
    key = args[0]
    lst = list_store.get(key)
    if not lst:
        return None
    return lst.popleft()

def handle_rpop(args: list) -> str | None:
    if len(args) < 1:
        raise ValueError("ERR wrong number of arguments for 'RPOP' command")
    key = args[0]
    lst = list_store.get(key)
    if not lst:
        return None
    return lst.pop()

def handle_lrange(args: list) -> list[str]:
    if len(args) < 3:
        raise ValueError("ERR wrong number of arguments for 'LRANGE' command")
    key = args[0]
    start = int(args[1])
    stop = int(args[2])
    lst = list_store.get(key, deque())
    n = len(lst)
    if start < 0:
        start += n
    if stop < 0:
        stop += n
    return list(lst)[start:stop + 1]

def handle_llen(args: list) -> int:
    if len(args) < 1:
        raise ValueError("ERR wrong number of arguments for 'LLEN' command")
    key = args[0]
    lst = list_store.get(key, deque())
    return len(lst)

def handle_lindex(args: list) -> str | None:
    if len(args) < 2:
        raise ValueError("ERR wrong number of arguments for 'LINDEX' command")
    key = args[0]
    index = int(args[1])
    lst = list_store.get(key, deque())
    n = len(lst)
    if index < 0:
        index += n
    if 0 <= index < n:
        return list(lst)[index]
    return None

def handle_lset(args: list) -> str:
    if len(args) < 3:
        raise ValueError("ERR wrong number of arguments for 'LSET' command")
    key = args[0]
    index = int(args[1])
    value = args[2]
    lst = list_store.get(key, deque())
    n = len(lst)
    if index < 0:
        index += n
    if 0 <= index < n:
        lst[index] = value
        return "OK"
    raise IndexError("ERR index out of range")

LIST_COMMANDS = {
    "LPUSH": handle_lpush,
    "RPUSH": handle_rpush,
    "LPOP": handle_lpop,
    "RPOP": handle_rpop,
    "LRANGE": handle_lrange,
    "LLEN": handle_llen,
    "LINDEX": handle_lindex,
    "LSET": handle_lset,
}