import asyncio
import pickle
from protocol import parse_resp, encode_resp
from command.string import store, expires, STRING_COMMANDS
from command.sorted_set import zset_store, ZSET_COMMANDS
from command.hash import hash_store, HASH_COMMANDS
from command.set import set_store, SET_COMMANDS
from command.list import list_store, LIST_COMMANDS

ALL_COMMANDS = {**STRING_COMMANDS, **ZSET_COMMANDS, **HASH_COMMANDS, **SET_COMMANDS, **LIST_COMMANDS}


def snapshot() -> bytes:
    """将所有内存数据序列化为字节，用于全量同步。"""
    snap = {
        'store': store,
        'expires': expires,
        'zset_store': zset_store,
        'hash_store': hash_store,
        'set_store': set_store,
        'list_store': list_store,
    }
    return pickle.dumps(snap)


def load_snapshot(data: bytes) -> None:
    """从快照字节中恢复所有内存数据，用于从节点装载。"""
    snap = pickle.loads(data)
    store.clear()
    store.update(snap.get('store', {}))
    expires.clear()
    expires.update(snap.get('expires', {}))
    zset_store.clear()
    zset_store.update(snap.get('zset_store', {}))
    hash_store.clear()
    hash_store.update(snap.get('hash_store', {}))
    set_store.clear()
    set_store.update(snap.get('set_store', {}))
    list_store.clear()
    list_store.update(snap.get('list_store', {}))


async def connect_to_master(host: str, port: int):
    """从节点连接主节点：带重试的全量同步 + 持续接收增量命令。"""
    while True:
        try:
            reader, writer = await asyncio.open_connection(host, port)
            print(f"[replica] 已连接主节点 {host}:{port}")
        except ConnectionRefusedError:
            print("[replica] 主节点未就绪，5秒后重试...")
            await asyncio.sleep(5)
            continue

        try:
            # 握手：告诉主节点"我是从节点"
            writer.write(encode_resp(['SYNC']).encode())
            await writer.drain()

            # 读快照：先读8字节长度头，再读快照内容
            length = int.from_bytes(await reader.readexactly(8), 'big')
            load_snapshot(await reader.readexactly(length))
            print("[replica] 快照装载完成，开始接收增量命令")

            # 持续接收主节点推送的增量命令并执行
            while True:
                header = await reader.readline()
                if not header:
                    break
                lines = [header.decode().strip()]
                if lines[0].startswith('*'):
                    count = int(lines[0][1:])
                    for _ in range(count):
                        lines.append((await reader.readline()).decode().strip())
                        lines.append((await reader.readline()).decode().strip())
                command, _ = parse_resp(lines)
                handler = ALL_COMMANDS.get(command[0].upper())
                if handler:
                    try:
                        handler(command[1:])
                    except Exception:
                        pass

        except (ConnectionResetError, asyncio.IncompleteReadError, EOFError):
            print("[replica] 与主节点断开，5秒后重连...")
            await asyncio.sleep(5)
