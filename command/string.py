import time
from collections import OrderedDict

MAX_KEYS = 100  # LRU 容量上限

store: OrderedDict[str, str] = OrderedDict()  # 尾部 = 最近使用，头部 = 最久未用
expires: dict[str, float] = {}  # key -> 绝对过期时间戳


def handle_ping(args: list) -> str:
    return args[0] if args else "PONG"


def handle_set(args: list) -> str:
    if len(args) < 2:
        raise ValueError("ERR wrong number of arguments for 'SET' command")
    key, value = args[0], args[1]
    if key not in store and len(store) >= MAX_KEYS:
        oldest_key, _ = store.popitem(last=False)
        expires.pop(oldest_key, None)
    store[key] = value
    store.move_to_end(key)
    expires.pop(key, None)  # SET 重置过期时间
    return "OK"


def handle_get(args: list) -> str | None:
    if len(args) < 1:
        raise ValueError("ERR wrong number of arguments for 'GET' command")
    key = args[0]
    expired_at = expires.get(key)
    if expired_at is not None and time.time() > expired_at:
        # 键已过期，删除并返回 nil
        del store[key]
        del expires[key]
        return None
    value = store.get(key)
    if value is not None:
        store.move_to_end(key)  # 标记为最近使用
    return value


def handle_del(args: list) -> int:
    if len(args) < 1:
        raise ValueError("ERR wrong number of arguments for 'DEL' command")
    count = 0
    for key in args:
        if key in store:
            del store[key]
            expires.pop(key, None)
            count += 1
    return count


def handle_expire(args: list) -> int:
    if len(args) != 2:
        raise ValueError("ERR wrong number of arguments for 'EXPIRE' command")
    key = args[0]
    try:
        seconds = int(args[1])
    except ValueError:
        raise ValueError("ERR value is not an integer or out of range")
    if key not in store:
        return 0
    expires[key] = time.time() + seconds
    return 1


def handle_expireat(args: list) -> int:
    if len(args) != 2:
        raise ValueError("ERR wrong number of arguments for 'EXPIREAT' command")
    key = args[0]
    try:
        timestamp = float(args[1])
    except ValueError:
        raise ValueError("ERR value is not an integer or out of range")
    if key not in store:
        return 0
    expires[key] = timestamp
    return 1


STRING_COMMANDS = {
    'PING': handle_ping,
    'SET': handle_set,
    'GET': handle_get,
    'DEL': handle_del,
    'EXPIRE': handle_expire,
    'EXPIREAT': handle_expireat,
}
