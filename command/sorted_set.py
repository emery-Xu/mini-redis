from structures.skiplist import SkipList

zset_store: dict[str, 'SortedSet'] = {}

class SortedSet:
    def __init__(self):
        self.hash = {}
        self.skiplist = SkipList()

    def add(self, member: str, score: float):
        if member in self.hash:
            old_score = self.hash[member]
            if old_score == score:
                return  # 成员已存在且分数未变，无需更新
            self.skiplist.delete(member)  # 删除旧节点
        self.hash[member] = score
        self.skiplist.insert(score, member)  # 插入新节点

    def remove(self, member: str):
        if member not in self.hash:
            return
        self.skiplist.delete(member)
        del self.hash[member]

    def get(self, member: str) -> float | None:
        return self.hash.get(member, None)

    def range_by_rank(self, start: int, stop: int) -> list[str]:
        return self.skiplist.range_by_rank(start, stop)

    def range_by_score(self, min_score: float, max_score: float) -> list[str]:
        return [member for member, score in self.skiplist.range_by_score(min_score, max_score)]

    def rank(self, member: str) -> int | None:
        if member not in self.hash:
            return None
        score = self.hash[member]
        return self.skiplist.get_rank(score, member)-1

def handle_add(args: list) -> int:
    if len(args) < 3:
        raise ValueError("ERR wrong number of arguments for 'ZADD' command")
    key = args[0]
    score = float(args[1])
    member = args[2]

    zset = zset_store.setdefault(key, SortedSet())
    zset.add(member, score)
    return 1

def handle_del(args: list) -> int:
    if len(args) < 2:
        raise ValueError("ERR wrong number of arguments for 'ZREM' command")
    key = args[0]
    member = args[1]

    zset = zset_store.get(key)
    if not zset or member not in zset.hash:
        return 0  # 成员不存在

    zset.remove(member)
    return 1

def handle_score(args: list) -> float | None:
    if len(args) < 2:
        raise ValueError("ERR wrong number of arguments for 'ZSCORE' command")
    key = args[0]
    member = args[1]

    zset = zset_store.get(key)
    if not zset:
        return None
    score = zset.hash.get(member, None)
    return str(score) if score is not None else None

def handle_range_by_rank(args: list) -> list[str]:
    if len(args) < 3:
        raise ValueError("ERR wrong number of arguments for 'ZRANGE' command")
    key = args[0]
    start = int(args[1])
    stop = int(args[2])

    zset = zset_store.get(key)
    if not zset:
        return []

    pairs = zset.skiplist.range_by_rank(start, stop)
    return [member for member, score in pairs]

def handle_range_by_score(args: list) -> list[str]:
    if len(args) < 3:
        raise ValueError("ERR wrong number of arguments for 'ZRANGEBYSCORE' command")
    key = args[0]
    min_score = float(args[1])
    max_score = float(args[2])

    zset = zset_store.get(key)
    if not zset:
        return []

    return zset.range_by_score(min_score, max_score)

def handle_rank(args: list) -> int | None:
    if len(args) < 2:
        raise ValueError("ERR wrong number of arguments for 'ZRANK' command")
    key = args[0]
    member = args[1]

    zset = zset_store.get(key)
    if not zset:
        return None

    return zset.rank(member)

ZSET_COMMANDS = {
    'ZADD': handle_add,
    'ZREM': handle_del,
    'ZRANK': handle_rank,
    'ZSCORE': handle_score,
    'ZRANGE': handle_range_by_rank,
    'ZRANGEBYSCORE': handle_range_by_score,
}