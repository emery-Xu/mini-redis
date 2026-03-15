set_store = {}

def handle_sadd(args: list):
    if len(args) < 2:
        raise ValueError("ERR wrong number of arguments for 'SADD' command")
    key = args[0]
    members = args[1:]

    s = set_store.setdefault(key, set())
    count = 0
    for member in members:
        if member not in s:
            s.add(member)
            count += 1
    return count

def handle_srem(args: list):
    if len(args) < 2:
        raise ValueError("ERR wrong number of arguments for 'SREM' command")
    key = args[0]
    members = args[1:]

    s = set_store.get(key)
    if not s:
        return 0

    count = 0
    for member in members:
        if member in s:
            s.remove(member)
            count += 1
    return count

def handle_sismember(args: list):
    if len(args) < 2:
        raise ValueError("ERR wrong number of arguments for 'SISMEMBER' command")
    key = args[0]
    member = args[1]

    s = set_store.get(key)
    if not s:
        return 0
    return 1 if member in s else 0

def handle_smembers(args: list):
    if len(args) < 1:
        raise ValueError("ERR wrong number of arguments for 'SMEMBERS' command")
    key = args[0]

    s = set_store.get(key)
    if not s:
        return []
    return list(s)

def handle_scard(args: list):
    if len(args) < 1:
        raise ValueError("ERR wrong number of arguments for 'SCARD' command")
    key = args[0]

    s = set_store.get(key)
    if not s:
        return 0
    return len(s)

def handle_sunion(args: list):
    if len(args) < 2:
        raise ValueError("ERR wrong number of arguments for 'SUNION' command")

    s = set()
    for arg in args:
        s.update(set_store.get(arg, set()))
    return list(s)

def handle_sinter(args: list):
    if len(args) < 2:
        raise ValueError("ERR wrong number of arguments for 'SINTER' command")

    s = None
    for arg in args:
        if s is None:
            s = set_store.get(arg, set()).copy()
        else:
            s.intersection_update(set_store.get(arg, set()))
    return list(s) if s is not None else []


def handle_sdiff(args: list):
    if len(args) < 2:
        raise ValueError("ERR wrong number of arguments for 'SDIFF' command")
    s = set_store.get(args[0], set()).copy()
    for arg in args[1:]:
        s.difference_update(set_store.get(arg, set()))
    return list(s)


SET_COMMANDS = {
    'SADD': handle_sadd,
    'SREM': handle_srem,
    'SISMEMBER': handle_sismember,
    'SMEMBERS': handle_smembers,
    'SCARD': handle_scard,
    'SUNION': handle_sunion,
    'SINTER': handle_sinter,
    'SDIFF': handle_sdiff,
}