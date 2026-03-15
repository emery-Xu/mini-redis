"""
Mini Redis 自动化测试套件
运行方式: pytest test_mini_redis.py -v
"""
import os
import sys
import time
import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from protocol import parse_resp, encode_resp
from command.string import store, expires, STRING_COMMANDS, MAX_KEYS
from command.sorted_set import zset_store, ZSET_COMMANDS
from command.hash import hash_store, HASH_COMMANDS
from command.set import set_store, SET_COMMANDS
from command.list import list_store, LIST_COMMANDS
from aof import AOF


# ──────────────────────────────────────────────────────────────
# Fixture：每个测试前后清空所有模块级 store，防止测试间互相污染
# ──────────────────────────────────────────────────────────────

@pytest.fixture(autouse=True)
def clear_stores():
    store.clear()
    expires.clear()
    zset_store.clear()
    hash_store.clear()
    set_store.clear()
    list_store.clear()
    yield
    store.clear()
    expires.clear()
    zset_store.clear()
    hash_store.clear()
    set_store.clear()
    list_store.clear()


# ──────────────────────────────────────────────────────────────
# Protocol 测试
# ──────────────────────────────────────────────────────────────

class TestProtocol:
    def test_encode_string(self):
        assert encode_resp("OK") == "$2\r\nOK\r\n"

    def test_encode_int(self):
        assert encode_resp(42) == ":42\r\n"

    def test_encode_none(self):
        assert encode_resp(None) == "$-1\r\n"

    def test_encode_list(self):
        assert encode_resp(["a", "b"]) == "*2\r\n$1\r\na\r\n$1\r\nb\r\n"

    def test_encode_error(self):
        assert encode_resp(Exception("ERR test")) == "-ERR test\r\n"

    def test_parse_simple_string(self):
        result, _ = parse_resp(["+OK"])
        assert result == "OK"

    def test_parse_bulk_string(self):
        result, _ = parse_resp(["$3", "foo"])
        assert result == "foo"

    def test_parse_null_bulk(self):
        result, _ = parse_resp(["$-1"])
        assert result is None

    def test_parse_integer(self):
        result, _ = parse_resp([":42"])
        assert result == 42

    def test_parse_array(self):
        result, _ = parse_resp(["*2", "$3", "SET", "$3", "foo"])
        assert result == ["SET", "foo"]

    def test_roundtrip_command(self):
        cmd = ["SET", "mykey", "myvalue"]
        encoded = encode_resp(cmd)
        lines = [l for l in encoded.split('\r\n') if l]
        result, _ = parse_resp(lines)
        assert result == cmd


# ──────────────────────────────────────────────────────────────
# String 命令测试
# ──────────────────────────────────────────────────────────────

class TestString:
    def test_ping_no_args(self):
        assert STRING_COMMANDS['PING']([]) == "PONG"

    def test_ping_with_message(self):
        assert STRING_COMMANDS['PING'](["hello"]) == "hello"

    def test_set_and_get(self):
        assert STRING_COMMANDS['SET'](["key", "value"]) == "OK"
        assert STRING_COMMANDS['GET'](["key"]) == "value"

    def test_get_missing_key(self):
        assert STRING_COMMANDS['GET'](["missing"]) is None

    def test_set_overwrites_existing(self):
        STRING_COMMANDS['SET'](["key", "v1"])
        STRING_COMMANDS['SET'](["key", "v2"])
        assert STRING_COMMANDS['GET'](["key"]) == "v2"

    def test_set_clears_ttl(self):
        STRING_COMMANDS['SET'](["key", "v1"])
        STRING_COMMANDS['EXPIRE'](["key", "100"])
        assert "key" in expires
        STRING_COMMANDS['SET'](["key", "v2"])
        assert "key" not in expires

    def test_del_existing(self):
        STRING_COMMANDS['SET'](["key", "value"])
        assert STRING_COMMANDS['DEL'](["key"]) == 1
        assert STRING_COMMANDS['GET'](["key"]) is None

    def test_del_missing(self):
        assert STRING_COMMANDS['DEL'](["missing"]) == 0

    def test_del_multiple_keys(self):
        STRING_COMMANDS['SET'](["k1", "v1"])
        STRING_COMMANDS['SET'](["k2", "v2"])
        assert STRING_COMMANDS['DEL'](["k1", "k2", "k3"]) == 2

    def test_expire_sets_ttl(self):
        STRING_COMMANDS['SET'](["key", "value"])
        assert STRING_COMMANDS['EXPIRE'](["key", "10"]) == 1
        assert "key" in expires
        assert STRING_COMMANDS['GET'](["key"]) == "value"

    def test_expire_missing_key(self):
        assert STRING_COMMANDS['EXPIRE'](["missing", "10"]) == 0

    def test_expireat_in_past_expires_key(self):
        STRING_COMMANDS['SET'](["key", "value"])
        past_ts = str(time.time() - 1)
        STRING_COMMANDS['EXPIREAT'](["key", past_ts])
        assert STRING_COMMANDS['GET'](["key"]) is None

    def test_lru_eviction_at_capacity(self):
        for i in range(MAX_KEYS):
            STRING_COMMANDS['SET']([f"key{i}", f"val{i}"])
        assert len(store) == MAX_KEYS
        STRING_COMMANDS['SET'](["overflow", "x"])
        assert len(store) == MAX_KEYS  # 仍然是最大容量，最旧的 key 被淘汰
        assert STRING_COMMANDS['GET'](["key0"]) is None  # key0 是最旧的，应被淘汰


# ──────────────────────────────────────────────────────────────
# Hash 命令测试
# ──────────────────────────────────────────────────────────────

class TestHash:
    def test_hset_single_field(self):
        assert HASH_COMMANDS['HSET'](["h", "f1", "v1"]) == 1
        assert HASH_COMMANDS['HGET'](["h", "f1"]) == "v1"

    def test_hset_multiple_fields(self):
        assert HASH_COMMANDS['HSET'](["h", "f1", "v1", "f2", "v2"]) == 2
        assert HASH_COMMANDS['HGET'](["h", "f1"]) == "v1"
        assert HASH_COMMANDS['HGET'](["h", "f2"]) == "v2"

    def test_hset_update_returns_zero_new(self):
        HASH_COMMANDS['HSET'](["h", "f1", "v1"])
        assert HASH_COMMANDS['HSET'](["h", "f1", "v2"]) == 0
        assert HASH_COMMANDS['HGET'](["h", "f1"]) == "v2"

    def test_hget_missing_key(self):
        assert HASH_COMMANDS['HGET'](["missing", "f1"]) is None

    def test_hget_missing_field(self):
        HASH_COMMANDS['HSET'](["h", "f1", "v1"])
        assert HASH_COMMANDS['HGET'](["h", "f2"]) is None

    def test_hdel_existing(self):
        HASH_COMMANDS['HSET'](["h", "f1", "v1", "f2", "v2"])
        assert HASH_COMMANDS['HDEL'](["h", "f1"]) == 1
        assert HASH_COMMANDS['HGET'](["h", "f1"]) is None

    def test_hdel_missing_key(self):
        assert HASH_COMMANDS['HDEL'](["missing", "f1"]) == 0

    def test_hgetall(self):
        HASH_COMMANDS['HSET'](["h", "f1", "v1", "f2", "v2"])
        result = HASH_COMMANDS['HGETALL'](["h"])
        # 返回 [field, value, field, value, ...]
        assert set(result[0::2]) == {"f1", "f2"}
        assert set(result[1::2]) == {"v1", "v2"}

    def test_hlen(self):
        HASH_COMMANDS['HSET'](["h", "f1", "v1", "f2", "v2"])
        assert HASH_COMMANDS['HLEN'](["h"]) == 2

    def test_hexists_existing(self):
        HASH_COMMANDS['HSET'](["h", "f1", "v1"])
        assert HASH_COMMANDS['HEXISTS'](["h", "f1"]) == 1

    def test_hexists_missing(self):
        HASH_COMMANDS['HSET'](["h", "f1", "v1"])
        assert HASH_COMMANDS['HEXISTS'](["h", "f2"]) == 0


# ──────────────────────────────────────────────────────────────
# Set 命令测试
# ──────────────────────────────────────────────────────────────

class TestSet:
    def test_sadd_and_scard(self):
        assert SET_COMMANDS['SADD'](["s", "a", "b", "c"]) == 3
        assert SET_COMMANDS['SCARD'](["s"]) == 3

    def test_sadd_duplicate_not_counted(self):
        SET_COMMANDS['SADD'](["s", "a"])
        assert SET_COMMANDS['SADD'](["s", "a"]) == 0

    def test_srem_existing(self):
        SET_COMMANDS['SADD'](["s", "a", "b"])
        assert SET_COMMANDS['SREM'](["s", "a"]) == 1
        assert SET_COMMANDS['SISMEMBER'](["s", "a"]) == 0

    def test_srem_missing_key(self):
        assert SET_COMMANDS['SREM'](["missing", "a"]) == 0

    def test_sismember_true(self):
        SET_COMMANDS['SADD'](["s", "a"])
        assert SET_COMMANDS['SISMEMBER'](["s", "a"]) == 1

    def test_sismember_false(self):
        assert SET_COMMANDS['SISMEMBER'](["s", "a"]) == 0

    def test_smembers(self):
        SET_COMMANDS['SADD'](["s", "a", "b", "c"])
        assert set(SET_COMMANDS['SMEMBERS'](["s"])) == {"a", "b", "c"}

    def test_sunion(self):
        SET_COMMANDS['SADD'](["s1", "a", "b"])
        SET_COMMANDS['SADD'](["s2", "b", "c"])
        assert set(SET_COMMANDS['SUNION'](["s1", "s2"])) == {"a", "b", "c"}

    def test_sinter(self):
        SET_COMMANDS['SADD'](["s1", "a", "b"])
        SET_COMMANDS['SADD'](["s2", "b", "c"])
        assert set(SET_COMMANDS['SINTER'](["s1", "s2"])) == {"b"}

    def test_sdiff(self):
        SET_COMMANDS['SADD'](["s1", "a", "b"])
        SET_COMMANDS['SADD'](["s2", "b", "c"])
        assert set(SET_COMMANDS['SDIFF'](["s1", "s2"])) == {"a"}


# ──────────────────────────────────────────────────────────────
# List 命令测试
# ──────────────────────────────────────────────────────────────

class TestList:
    def test_rpush_and_lrange(self):
        assert LIST_COMMANDS['RPUSH'](["l", "a", "b", "c"]) == 3
        assert LIST_COMMANDS['LRANGE'](["l", "0", "-1"]) == ["a", "b", "c"]

    def test_lpush_prepends(self):
        LIST_COMMANDS['LPUSH'](["l", "a", "b", "c"])
        # LPUSH 每次插到头部：先插 a, 再插 b 到 a 前，再插 c 到 b 前 → [c, b, a]
        assert LIST_COMMANDS['LRANGE'](["l", "0", "-1"]) == ["c", "b", "a"]

    def test_lpop(self):
        LIST_COMMANDS['RPUSH'](["l", "a", "b"])
        assert LIST_COMMANDS['LPOP'](["l"]) == "a"

    def test_rpop(self):
        LIST_COMMANDS['RPUSH'](["l", "a", "b"])
        assert LIST_COMMANDS['RPOP'](["l"]) == "b"

    def test_llen(self):
        LIST_COMMANDS['RPUSH'](["l", "a", "b", "c"])
        assert LIST_COMMANDS['LLEN'](["l"]) == 3

    def test_lindex_positive(self):
        LIST_COMMANDS['RPUSH'](["l", "a", "b", "c"])
        assert LIST_COMMANDS['LINDEX'](["l", "0"]) == "a"
        assert LIST_COMMANDS['LINDEX'](["l", "2"]) == "c"

    def test_lindex_negative(self):
        LIST_COMMANDS['RPUSH'](["l", "a", "b", "c"])
        assert LIST_COMMANDS['LINDEX'](["l", "-1"]) == "c"

    def test_lindex_out_of_range(self):
        LIST_COMMANDS['RPUSH'](["l", "a"])
        assert LIST_COMMANDS['LINDEX'](["l", "99"]) is None

    def test_lset(self):
        LIST_COMMANDS['RPUSH'](["l", "a", "b", "c"])
        assert LIST_COMMANDS['LSET'](["l", "1", "x"]) == "OK"
        assert LIST_COMMANDS['LINDEX'](["l", "1"]) == "x"

    def test_lpop_empty(self):
        assert LIST_COMMANDS['LPOP'](["missing"]) is None

    def test_lrange_subrange(self):
        LIST_COMMANDS['RPUSH'](["l", "a", "b", "c", "d"])
        assert LIST_COMMANDS['LRANGE'](["l", "1", "2"]) == ["b", "c"]


# ──────────────────────────────────────────────────────────────
# Sorted Set 命令测试
# ──────────────────────────────────────────────────────────────

class TestSortedSet:
    def test_zadd_and_zscore(self):
        assert ZSET_COMMANDS['ZADD'](["z", "1.0", "alpha"]) == 1
        assert ZSET_COMMANDS['ZSCORE'](["z", "alpha"]) == "1.0"

    def test_zscore_missing(self):
        assert ZSET_COMMANDS['ZSCORE'](["z", "missing"]) is None

    def test_zrank(self):
        ZSET_COMMANDS['ZADD'](["z", "1.0", "alpha"])
        ZSET_COMMANDS['ZADD'](["z", "2.0", "beta"])
        assert ZSET_COMMANDS['ZRANK'](["z", "alpha"]) == 0
        assert ZSET_COMMANDS['ZRANK'](["z", "beta"]) == 1

    def test_zrank_missing(self):
        assert ZSET_COMMANDS['ZRANK'](["z", "missing"]) is None

    def test_zrange_full(self):
        ZSET_COMMANDS['ZADD'](["z", "1.0", "alpha"])
        ZSET_COMMANDS['ZADD'](["z", "2.0", "beta"])
        ZSET_COMMANDS['ZADD'](["z", "3.0", "gamma"])
        assert ZSET_COMMANDS['ZRANGE'](["z", "0", "-1"]) == ["alpha", "beta", "gamma"]

    def test_zrange_subrange(self):
        ZSET_COMMANDS['ZADD'](["z", "1.0", "alpha"])
        ZSET_COMMANDS['ZADD'](["z", "2.0", "beta"])
        ZSET_COMMANDS['ZADD'](["z", "3.0", "gamma"])
        assert ZSET_COMMANDS['ZRANGE'](["z", "0", "1"]) == ["alpha", "beta"]

    def test_zrangebyscore(self):
        ZSET_COMMANDS['ZADD'](["z", "1.0", "alpha"])
        ZSET_COMMANDS['ZADD'](["z", "2.0", "beta"])
        ZSET_COMMANDS['ZADD'](["z", "3.0", "gamma"])
        assert ZSET_COMMANDS['ZRANGEBYSCORE'](["z", "1.0", "2.0"]) == ["alpha", "beta"]

    def test_zrem_existing(self):
        ZSET_COMMANDS['ZADD'](["z", "1.0", "alpha"])
        assert ZSET_COMMANDS['ZREM'](["z", "alpha"]) == 1
        assert ZSET_COMMANDS['ZSCORE'](["z", "alpha"]) is None

    def test_zrem_missing(self):
        assert ZSET_COMMANDS['ZREM'](["z", "missing"]) == 0

    def test_zadd_update_score(self):
        ZSET_COMMANDS['ZADD'](["z", "1.0", "alpha"])
        ZSET_COMMANDS['ZADD'](["z", "5.0", "alpha"])
        assert ZSET_COMMANDS['ZSCORE'](["z", "alpha"]) == "5.0"
        assert ZSET_COMMANDS['ZRANK'](["z", "alpha"]) == 0  # 仍是唯一成员


# ──────────────────────────────────────────────────────────────
# AOF 持久化测试
# ──────────────────────────────────────────────────────────────

class TestAOF:
    def test_flush_and_restart_returns_commands(self, tmp_path):
        filepath = str(tmp_path / "test.aof")
        aof = AOF(filepath)
        aof.add_to_buffer(["SET", "key1", "value1"])
        aof.add_to_buffer(["SET", "key2", "value2"])
        aof.flush()

        commands = aof.restart()
        assert commands == [["SET", "key1", "value1"], ["SET", "key2", "value2"]]

    def test_aof_replay_restores_string_data(self, tmp_path):
        filepath = str(tmp_path / "test.aof")
        aof = AOF(filepath)
        aof.add_to_buffer(["SET", "foo", "bar"])
        aof.flush()

        store.clear()
        ALL = {**STRING_COMMANDS}
        for cmd in aof.restart():
            handler = ALL.get(cmd[0].upper())
            if handler:
                handler(cmd[1:])

        assert STRING_COMMANDS['GET'](["foo"]) == "bar"

    def test_aof_replay_restores_hash_data(self, tmp_path):
        filepath = str(tmp_path / "test.aof")
        aof = AOF(filepath)
        aof.add_to_buffer(["HSET", "myhash", "field1", "val1"])
        aof.flush()

        hash_store.clear()
        ALL = {**HASH_COMMANDS}
        for cmd in aof.restart():
            handler = ALL.get(cmd[0].upper())
            if handler:
                handler(cmd[1:])

        assert HASH_COMMANDS['HGET'](["myhash", "field1"]) == "val1"

    def test_aof_multiple_types(self, tmp_path):
        filepath = str(tmp_path / "test.aof")
        aof = AOF(filepath)
        aof.add_to_buffer(["SET", "str_key", "hello"])
        aof.add_to_buffer(["SADD", "my_set", "x", "y"])
        aof.add_to_buffer(["RPUSH", "my_list", "1", "2", "3"])
        aof.flush()

        store.clear()
        set_store.clear()
        list_store.clear()

        ALL = {**STRING_COMMANDS, **SET_COMMANDS, **LIST_COMMANDS}
        for cmd in aof.restart():
            handler = ALL.get(cmd[0].upper())
            if handler:
                handler(cmd[1:])

        assert STRING_COMMANDS['GET'](["str_key"]) == "hello"
        assert set(SET_COMMANDS['SMEMBERS'](["my_set"])) == {"x", "y"}
        assert LIST_COMMANDS['LRANGE'](["my_list", "0", "-1"]) == ["1", "2", "3"]
