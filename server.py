import asyncio
import os
import time
from protocol import parse_resp, encode_resp
from command.string import STRING_COMMANDS
from command.sorted_set import ZSET_COMMANDS
from command.hash import HASH_COMMANDS
from command.set import SET_COMMANDS
from command.list import LIST_COMMANDS
from aof import AOF
from command.string import expires, store
from replication import snapshot, connect_to_master

ALL_COMMANDS = {**STRING_COMMANDS, **ZSET_COMMANDS, **HASH_COMMANDS, **SET_COMMANDS, **LIST_COMMANDS}

WRITE_COMMANDS = {
    'SET', 'DEL',
    'ZADD', 'ZREM',
    'HSET', 'HDEL',
    'SADD', 'SREM',
    'LPUSH', 'RPUSH', 'LPOP', 'RPOP',
    'EXPIREAT',
}

aof = AOF('appendonly.aof')
replica_writers: list[asyncio.StreamWriter] = []


async def read_command(reader: asyncio.StreamReader) -> list[str] | None:
    """从 TCP 流里读取一条完整的 RESP 命令，返回解析后的字符串列表。

    RESP 命令格式（以 SET name Tom 为例）：
      *3\r\n        ← 数组，3 个元素
      $3\r\nSET\r\n  ← bulk string
      $4\r\nname\r\n
      $3\r\nTom\r\n
    """
    header = await reader.readline()
    if not header:
        return None  # 客户端断开连接

    lines = [header.decode().strip()]

    if lines[0].startswith('*'):
        count = int(lines[0][1:])
        for _ in range(count):
            bulk_header = (await reader.readline()).decode().strip()
            bulk_content = (await reader.readline()).decode().strip()
            lines.append(bulk_header)
            lines.append(bulk_content)

    command, _ = parse_resp(lines)
    return command  # 例如 ['SET', 'name', 'Tom']


async def handle_replica_connect(reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
    """处理从节点的全量同步请求，发送快照后将其加入广播列表。"""
    addr = writer.get_extra_info('peername')
    print(f"[+] 从节点连接：{addr}")
    data = snapshot()
    # 先发快照长度（8字节大端），再发快照内容，从节点用长度确定读取边界
    writer.write(len(data).to_bytes(8, 'big') + data)
    await writer.drain()
    replica_writers.append(writer)
    print(f"[+] 快照已发送给从节点 {addr}，等待后续同步")


async def handle_client(reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
    """每个客户端连接对应一个协程，循环处理命令直到断开。"""
    addr = writer.get_extra_info('peername')
    print(f"[+] 新连接：{addr}")

    # 先读第一条命令，判断是否是从节点握手
    first_command = await read_command(reader)
    if first_command and first_command[0].upper() == 'SYNC':
        await handle_replica_connect(reader, writer)
        return

    try:
        command = first_command
        while command is not None:

            cmd_name = command[0].upper()
            args = command[1:]

            handler = ALL_COMMANDS.get(cmd_name)
            if handler is None:
                response = encode_resp(Exception(f"ERR unknown command '{cmd_name}'"))
            else:
                try:
                    result = handler(args)
                    response = encode_resp(result)
                    if cmd_name == 'EXPIRE' and result == 1:
                        # 写入绝对时间戳，避免重放时过期时间偏移
                        aof.add_to_buffer(['EXPIREAT', args[0], str(expires[args[0]])])
                        failed = []
                        for replica in replica_writers:
                            try:
                                replica.write(encode_resp(['EXPIREAT', args[0], str(expires[args[0]])]).encode())
                                await replica.drain()
                            except Exception:
                                failed.append(replica)
                        for r in failed:
                            replica_writers.remove(r)
                    elif cmd_name in WRITE_COMMANDS:
                        aof.add_to_buffer(command)
                        failed = []
                        for replica in replica_writers:
                            try:
                                replica.write(encode_resp(command).encode())
                                await replica.drain()
                            except Exception:
                                failed.append(replica)
                        for r in failed:
                            replica_writers.remove(r)
                except Exception as e:
                    response = encode_resp(e)
            # 仅仅是写入缓存区，需要drain保证不丢失
            writer.write(response.encode())
            await writer.drain()
            command = await read_command(reader)

    except (ConnectionResetError, asyncio.IncompleteReadError):
        pass
    finally:
        print(f"[-] 断开连接：{addr}")
        writer.close()


async def cleanup_expired_keys():
    """每秒扫描 expires，主动删除已过期但从未被访问的 key"""
    while True:
        await asyncio.sleep(1)
        now = time.time()
        expired = [key for key, ts in expires.items() if now > ts]
        for key in expired:
            store.pop(key, None)
            expires.pop(key, None)


async def flush_aof_periodically():
    """每秒将 AOF buffer 刷到磁盘（everysec 策略）"""
    while True:
        await asyncio.sleep(1)
        aof.flush()


async def main(host: str = '127.0.0.1', port: int = 6399, replicaof: tuple | None = None):
    # 启动时 replay AOF，恢复数据
    if os.path.exists('appendonly.aof'):
        for cmd in aof.restart():
            handler = ALL_COMMANDS.get(cmd[0].upper())
            if handler:
                try:
                    handler(cmd[1:])
                except Exception:
                    pass
        print("AOF 恢复完成")

    server = await asyncio.start_server(handle_client, host, port)
    asyncio.create_task(flush_aof_periodically())
    asyncio.create_task(cleanup_expired_keys())
    if replicaof:
        asyncio.create_task(connect_to_master(*replicaof))
        print(f"Mini Redis 从节点启动于 {host}:{port}，主节点：{replicaof[0]}:{replicaof[1]}")
    else:
        print(f"Mini Redis 主节点启动于 {host}:{port}")
    async with server:
        await server.serve_forever()


if __name__ == '__main__':
    import sys
    args = sys.argv[1:]
    port = int(args[args.index('--port') + 1]) if '--port' in args else 6399
    replicaof = None
    if '--replicaof' in args:
        idx = args.index('--replicaof')
        replicaof = (args[idx + 1], int(args[idx + 2]))
    asyncio.run(main(port=port, replicaof=replicaof))
