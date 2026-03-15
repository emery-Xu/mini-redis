from typing import Any


def parse_resp(lines: list, idx: int = 0):
    """收到处理后的数据 进行解析"""
    prefix = lines[idx][0]
    content = lines[idx][1:]

    if prefix == '+':
        return content, idx+1
    elif prefix == '-':
        raise Exception(content)
    elif prefix == ':':
        return int(content), idx+1
    elif prefix == '$':
        length = int(content)
        if length == -1:
            return None, idx+1
        return lines[idx+1], idx+2
    elif prefix == '*':
        count = int(content)
        result = []
        idx += 1
        for _ in range(count):
            item, idx = parse_resp(lines, idx)
            result.append(item)
        return result, idx

def encode_resp(value: Any):
    """将数据编码成 RESP 协议格式"""
    if isinstance(value, str):
        return f"${len(value)}\r\n{value}\r\n"
    elif isinstance(value, int):
        return f":{value}\r\n"
    elif value is None:
        return "$-1\r\n"
    elif isinstance(value, list):
        result = f"*{len(value)}\r\n"
        for item in value:
            result += encode_resp(item)
        return result
    elif isinstance(value, Exception):
        return f"-{str(value)}\r\n"
    else:
        raise TypeError("Unsupported type for RESP encoding")
