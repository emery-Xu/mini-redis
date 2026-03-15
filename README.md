# Mini Redis

A mini Redis server implemented from scratch in Python with asyncio. Built as a learning project to deeply understand network protocols, data structures, persistence, and concurrent programming.

用 Python + asyncio 从零实现的简化版 Redis 服务器。通过动手实现理解网络协议、数据结构、持久化和并发模型。

---

## Features / 功能特性

- **RESP Protocol** — Full encode/decode of Redis Serialization Protocol
- **5 Data Types** — String, Hash, List, Set, Sorted Set
- **AOF Persistence** — Append-Only File with everysec flush strategy
- **LRU Eviction** — Capacity-based eviction using `OrderedDict`
- **TTL Expiration** — Lazy deletion + background periodic scan
- **Async I/O** — Single-threaded asyncio handles multiple concurrent clients

---

## Quick Start / 快速开始

**Requirements:** Python 3.10+, no external dependencies.

```bash
# Start the server (listens on 127.0.0.1:6399)
python server.py

# Connect with redis-cli
redis-cli -p 6399

# Or run tests
pytest test_mini_redis.py
```

---

## Supported Commands / 支持的命令

| Type | Commands |
|------|----------|
| String | `PING` `SET` `GET` `DEL` `EXPIRE` `EXPIREAT` |
| Sorted Set | `ZADD` `ZREM` `ZRANK` `ZSCORE` `ZRANGE` `ZRANGEBYSCORE` |
| Hash | `HSET` `HGET` `HDEL` `HGETALL` `HLEN` `HEXISTS` |
| Set | `SADD` `SREM` `SISMEMBER` `SMEMBERS` `SCARD` `SUNION` `SINTER` `SDIFF` |
| List | `LPUSH` `RPUSH` `LPOP` `RPOP` `LRANGE` `LLEN` `LINDEX` `LSET` |

---

## Architecture / 架构

### Request Flow / 请求流程

```
Client                        Mini Redis Server
  |                                |
  |--- TCP connection ------------>|
  |--- RESP-encoded command ------>|  (1) TCP stream reassembly   server.read_command()
  |                                |  (2) RESP decode             protocol.parse_resp()
  |                                |  (3) Command dispatch        server.handle_client()
  |                                |  (4) Data structure op       command/*.py
  |                                |  (5) AOF write               aof.py
  |<--- RESP-encoded response -----|  (6) RESP encode             protocol.encode_resp()
```

**Two-layer parsing design:** `server.read_command()` reassembles raw TCP bytes into lines (network layer), then `protocol.parse_resp()` decodes the RESP format (protocol layer). Each layer has a single responsibility.

**两层解析设计：** `server.read_command()` 负责 TCP 字节流的粘包拆包，`protocol.parse_resp()` 负责 RESP 格式解析，各司其职。

### File Layout / 文件结构

```
mini-redis/
├── server.py              # asyncio server, command dispatch, background tasks
├── protocol.py            # RESP encode / decode
├── aof.py                 # Append-Only File persistence
├── replication.py         # (WIP) leader-follower replication
├── command/
│   ├── string.py          # String commands + LRU store + expires dict
│   ├── sorted_set.py      # Sorted Set with SortedSet class (skiplist + dict)
│   ├── hash.py            # Hash commands
│   ├── set.py             # Set commands
│   └── list.py            # List commands
├── structures/
│   └── skiplist.py        # Hand-written skiplist for Sorted Set
└── test_mini_redis.py     # Integration tests
```

### Data Structures / 数据结构

| Redis Type | Underlying Structure | Notes |
|------------|----------------------|-------|
| String | `OrderedDict` | Supports LRU eviction + TTL |
| Hash | `dict` of `dict` | `{key: {field: value}}` |
| List | `collections.deque` | O(1) push/pop on both ends |
| Sorted Set | Skiplist + `dict` | Skiplist for range queries, dict for O(1) point lookup |
| Set | `set` | O(1) add / membership test |

**Skiplist structure / 跳表示意：**

```
Level 3:  1 ────────────────────> 9
Level 2:  1 ────> 4 ────────────> 9
Level 1:  1 -> 3 -> 4 -> 5 -> 7 -> 9
```

O(log N) search and insert, no rotation needed — a practical alternative to balanced trees.

跳表通过多层稀疏索引实现 O(log N) 的查找和插入，无需旋转操作，是平衡树的工程友好替代方案。

---

## Design Decisions / 设计决策

### AOF over RDB
AOF records commands in RESP format rather than plain text. This reuses `parse_resp()` with no second parser needed, and RESP's length-prefix encoding is naturally binary-safe.

AOF 以 RESP 格式而非纯文本记录命令，复用了 `parse_resp()`，且 RESP 的长度前缀协议天然二进制安全。

### EXPIRE → EXPIREAT conversion
`EXPIRE` (relative TTL) is converted to `EXPIREAT` (absolute timestamp) before writing to AOF. This prevents time drift when replaying the log after a restart.

`EXPIRE` 写入 AOF 前转换为绝对时间戳 `EXPIREAT`，避免重放时过期时间偏移。

### Lazy delete + periodic scan
Expired keys are removed on access (lazy) and swept by a background coroutine every second (periodic). This balances responsiveness and memory efficiency.

惰性删除在访问时检查过期，定期扫描每秒主动清理，两者结合兼顾响应速度和内存利用率。

### LRU with OrderedDict
`OrderedDict` tracks access order natively. `move_to_end()` on every GET/SET, `popitem(last=False)` to evict the LRU key. No custom linked list needed.

`OrderedDict` 原生支持顺序追踪，每次访问调 `move_to_end()`，淘汰时调 `popitem(last=False)`，无需手写双向链表。

---

## Known Limitations / 已知局限

- `aof.flush()` is synchronous — blocks the event loop during disk write
- AOF replay has no handling for truncated (half-written) commands
- LRU eviction and TTL expiration only apply to the String type
- `WRITE_COMMANDS` in `server.py` must be kept in sync manually with command modules
- Replication (`replication.py`) is a work in progress

