import random

MAX_LEVEL = 16
P = 0.5


class SkipListNode:
    """跳表的一个节点，存 score + member，并持有每一层的 forward 指针。"""

    def __init__(self, score: float, member: str, level: int):
        self.score = score
        self.member = member
        # forward[i] 指向同层的下一个节点，共 level 层
        self.forward: list['SkipListNode | None'] = [None] * level


class SkipList:
    """
    跳表：有序数据结构，支持 O(log N) 插入、删除、查找。
    按 (score, member) 排序，score 相同时按 member 字典序。

    结构示意（MAX_LEVEL=4 时）：

    head (哨兵节点，不存数据)
    level3: head ──────────────────────────→ node(7) → None
    level2: head ──────────→ node(4) ───────→ node(7) → None
    level1: head → node(1) → node(4) → node(5) → node(7) → None
    """

    def __init__(self):
        # head 是哨兵节点，score/member 无意义，但持有所有层的指针
        self.head = SkipListNode(float('-inf'), '', MAX_LEVEL)
        self.level = 1      # 当前跳表实际使用的最高层数
        self.length = 0     # 元素数量

    # ──────────────────────────────────────────
    # 内部工具
    # ──────────────────────────────────────────

    def _random_level(self) -> int:
        """随机决定新节点的层数（抛硬币，最多 MAX_LEVEL 层）。"""
        lvl = 1
        while random.random() < P and lvl < MAX_LEVEL:
            lvl += 1
        return lvl

    def _less_than(self, score_a: float, member_a: str,
                   score_b: float, member_b: str) -> bool:
        """比较两个 (score, member) 的大小，score 相同时按 member 字典序。"""
        if score_a != score_b:
            return score_a < score_b
        return member_a < member_b

    # ──────────────────────────────────────────
    # 核心操作
    # ──────────────────────────────────────────

    def _find_update(self, score: float, member: str) -> list:
        """
        找到每一层中，目标位置的前驱节点，存入 update 列表。
        update[i] 表示：在第 i 层，新节点应该插在 update[i] 后面。

        这是插入和删除操作的共同前置步骤。
        """
        update = [None] * MAX_LEVEL
        curr = self.head

        for i in range(self.level-1, -1, -1):
            while (self._less_than(curr.forward[i].score if curr.forward[i] else float('inf'),
                               curr.forward[i].member if curr.forward[i] else '',
                               score, member)):
                curr = curr.forward[i]
            update[i] = curr

        return update

    def insert(self, score: float, member: str) -> None:
        """插入或更新一个成员。如果 member 已存在，先删除再插入（更新 score）。"""
        # 如果已存在，先删除（处理 score 变更的情况）
        if self.get_score(member) is not None:
            self.delete(member)

        update = self._find_update(score, member)
        lvl = self._random_level()

        # 如果新节点层数超过当前最高层，补全 update 的高层指向 head
        if lvl > self.level:
            for i in range(self.level, lvl):
                update[i] = self.head
            self.level = lvl

        new_node = SkipListNode(score, member, lvl)

        # 把新节点插入每一层的链表
        for i in range(lvl):
            new_node.forward[i] = update[i].forward[i]
            update[i].forward[i] = new_node

        self.length += 1

    def delete(self, member: str) -> bool:
        """删除指定 member，返回是否删除成功。"""
        score = self.get_score(member)
        if score is None:
            return False

        update = self._find_update(score, member)
        curr = update[0].forward[0]

        if curr is None or curr.member != member:
            return False

        for i in range(self.level):
            if update[i].forward[i] != curr:
                break
            update[i].forward[i] = curr.forward[i]

        # 收缩 level（如果高层变空了）
        while self.level > 1 and self.head.forward[self.level - 1] is None:
            self.level -= 1

        self.length -= 1
        return True

    def get_score(self, member: str) -> float | None:
        """查找 member 的 score，不存在返回 None。时间复杂度 O(N)（遍历底层链表）。"""
        curr = self.head.forward[0]
        while curr:
            if curr.member == member:
                return curr.score
            curr = curr.forward[0]
        return None

    def get_rank(self, score: float, member: str) -> int | None:
        """返回 (score, member) 的排名（从 1 开始），不存在返回 None。"""
        rank = 0
        curr = self.head

        for i in range(self.level - 1, -1, -1):
            while curr.forward[i] and self._less_than(
                curr.forward[i].score, curr.forward[i].member, score, member
            ):
                rank += 1
                curr = curr.forward[i]

        curr = curr.forward[0]
        if curr and curr.member == member:
            return rank + 1
        return None

    def range_by_score(self, min_score: float, max_score: float) -> list[tuple[str, float]]:
        """
        返回 score 在 [min_score, max_score] 区间的成员。
        利用跳表从顶层快速定位到第一个 score >= min_score 的节点，
        再沿底层链表遍历直到 score > max_score。
        返回 [(member, score), ...]，按 score 升序。
        """
        result = []
        curr = self.head

        # 从顶层往下，跳到最后一个 score < min_score 的节点
        for i in range(self.level - 1, -1, -1):
            while curr.forward[i] and curr.forward[i].score < min_score:
                curr = curr.forward[i]

        # 此时 curr.forward[0] 是第一个 score >= min_score 的节点
        curr = curr.forward[0]
        while curr and curr.score <= max_score:
            result.append((curr.member, curr.score))
            curr = curr.forward[0]

        return result

    def range_by_rank(self, start: int, stop: int) -> list[tuple[str, float]]:
        """
        返回排名在 [start, stop] 区间的成员（排名从 0 开始，支持负数索引）。
        返回 [(member, score), ...]，按 score 升序。
        """
        if stop < 0:
            stop = self.length + stop
        if start < 0:
            start = self.length + start

        result = []
        curr = self.head.forward[0]
        idx = 0

        while curr and idx <= stop:
            if idx >= start:
                result.append((curr.member, curr.score))
            curr = curr.forward[0]
            idx += 1

        return result
