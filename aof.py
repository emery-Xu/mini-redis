from protocol import encode_resp, parse_resp


class AOF:
    def __init__(self, filepath):
        self.filepath = filepath
        self.buffer = []

    def add_to_buffer(self, command: list):
        self.buffer.append(command)

    def flush(self):
        if not self.buffer:
            return
        with open(self.filepath, 'a') as f:
            for cmd in self.buffer:
                f.write(encode_resp(cmd))
        self.buffer.clear()

    def restart(self) -> list[list]:
        commands = []
        with open(self.filepath, 'r', newline='') as f:
            content = f.read()
        lines = [l for l in content.split('\r\n') if l]
        idx = 0
        while idx < len(lines):
            cmd, idx = parse_resp(lines, idx)
            commands.append(cmd)
        return commands
            