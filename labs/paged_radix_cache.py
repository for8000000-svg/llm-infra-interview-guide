"""Lab 5：迷你版分页 KV 分配器 + Radix 前缀缓存（纯 Python，可在 CPU 跑）。
目的：亲手实现 vLLM 的 block 分配/引用计数/抢占，以及 SGLang RadixAttention 的最长前缀匹配和 LRU 淘汰，
面试被问“page size 取 1 行不行”“块只用了 15 个 token 剩下能不能用”时有体感。
用法：python paged_radix_cache.py
"""
from __future__ import annotations
import itertools
import time


# ---------------- 分页块分配器（vLLM 风格） ----------------
class BlockAllocator:
    def __init__(self, num_blocks: int, block_size: int):
        self.block_size = block_size
        self.free = list(range(num_blocks))
        self.ref = [0] * num_blocks

    def alloc(self) -> int:
        if not self.free:
            raise MemoryError("no free KV block")
        b = self.free.pop()
        self.ref[b] = 1
        return b

    def incref(self, b: int):
        self.ref[b] += 1

    def decref(self, b: int):
        self.ref[b] -= 1
        assert self.ref[b] >= 0
        if self.ref[b] == 0:
            self.free.append(b)

    @property
    def num_free(self):
        return len(self.free)


class Sequence:
    def __init__(self, sid: int, tokens: list[int]):
        self.sid = sid
        self.tokens = list(tokens)
        self.block_table: list[int] = []

    def blocks_needed(self, block_size: int, extra: int = 0) -> int:
        n = len(self.tokens) + extra
        return (n + block_size - 1) // block_size - len(self.block_table)


class Scheduler:
    """极简 continuous batching：每步给所有 running 序列 decode 1 个 token，块不够时抢占（recompute）最晚进入的序列。"""

    def __init__(self, alloc: BlockAllocator):
        self.alloc = alloc
        self.waiting: list[Sequence] = []
        self.running: list[Sequence] = []
        self.preemptions = 0

    def add(self, seq: Sequence):
        self.waiting.append(seq)

    def _free(self, seq: Sequence):
        for b in seq.block_table:
            self.alloc.decref(b)
        seq.block_table.clear()

    def step(self):
        # 1) 为 running 序列的下一个 token 预留块，不够就抢占队尾
        for seq in list(self.running):
            while seq.blocks_needed(self.alloc.block_size, extra=1) > self.alloc.num_free:
                victim = self.running.pop()          # 最后加入的优先被抢占
                self._free(victim)
                self.waiting.insert(0, victim)        # recompute：回到 waiting 队首
                self.preemptions += 1
                if victim is seq:
                    break
            if seq not in self.running:
                continue
            for _ in range(seq.blocks_needed(self.alloc.block_size, extra=1)):
                seq.block_table.append(self.alloc.alloc())
            seq.tokens.append(0)                      # 假装 decode 出一个 token
        # 2) 接纳新请求（prefill）
        while self.waiting:
            seq = self.waiting[0]
            need = seq.blocks_needed(self.alloc.block_size)
            if need > self.alloc.num_free:
                break
            self.waiting.pop(0)
            for _ in range(need):
                seq.block_table.append(self.alloc.alloc())
            self.running.append(seq)


# ---------------- Radix 前缀缓存（SGLang 风格，token 粒度） ----------------
class RadixNode:
    _ids = itertools.count()

    def __init__(self, key: tuple[int, ...] = (), parent: RadixNode | None = None):
        self.id = next(self._ids)
        self.key = key                      # 这条边上的 token 序列
        self.children: dict[int, RadixNode] = {}
        self.parent = parent
        self.lock = 0                       # 正在被请求使用的引用计数
        self.last_access = time.monotonic()


class RadixCache:
    def __init__(self, capacity_tokens: int):
        self.root = RadixNode()
        self.capacity = capacity_tokens
        self.size = 0

    def match_prefix(self, tokens: list[int]) -> tuple[int, list[RadixNode]]:
        node, i, path = self.root, 0, []
        while i < len(tokens) and tokens[i] in node.children:
            child = node.children[tokens[i]]
            k = child.key
            j = 0
            while j < len(k) and i + j < len(tokens) and k[j] == tokens[i + j]:
                j += 1
            if j < len(k):                  # 部分匹配：分裂边
                child = self._split(child, j)
            child.last_access = time.monotonic()
            path.append(child)
            i += j
            node = child
            if j < len(k):
                break
        return i, path

    def _split(self, node: RadixNode, j: int) -> RadixNode:
        parent = node.parent
        mid = RadixNode(node.key[:j], parent)
        mid.lock = node.lock
        parent.children[node.key[0]] = mid
        node.key = node.key[j:]
        node.parent = mid
        mid.children[node.key[0]] = node
        return mid

    def insert(self, tokens: list[int]):
        matched, path = self.match_prefix(tokens)
        parent = path[-1] if path else self.root
        rest = tuple(tokens[matched:])
        if rest:
            self._evict(len(rest))
            node = RadixNode(rest, parent)
            parent.children[rest[0]] = node
            self.size += len(rest)

    def _leaves(self):
        stack = [self.root]
        while stack:
            n = stack.pop()
            if not n.children and n is not self.root:
                yield n
            stack.extend(n.children.values())

    def _evict(self, need: int):
        while self.size + need > self.capacity:
            cands = [n for n in self._leaves() if n.lock == 0]
            if not cands:
                raise MemoryError("all cached prefixes are in use")
            victim = min(cands, key=lambda n: n.last_access)   # LRU 叶子
            del victim.parent.children[victim.key[0]]
            self.size -= len(victim.key)


def demo():
    print("== 分页分配器 + 抢占 ==")
    sched = Scheduler(BlockAllocator(num_blocks=12, block_size=16))
    for sid in range(4):
        sched.add(Sequence(sid, list(range(40))))   # 每个 prompt 40 token -> 3 块
    for _ in range(30):
        sched.step()
    print("running:", [s.sid for s in sched.running], "waiting:", [s.sid for s in sched.waiting],
          "preemptions:", sched.preemptions, "free blocks:", sched.alloc.num_free)

    print("== Radix 前缀缓存 ==")
    cache = RadixCache(capacity_tokens=64)
    system = list(range(100, 130))                  # 30 token 的 system prompt
    cache.insert(system + [1, 2, 3])
    hit, _ = cache.match_prefix(system + [1, 2, 9, 9])
    print("第二个请求命中 token 数:", hit)          # 期望 32
    cache.insert(system + [1, 2, 9, 9])
    cache.insert(list(range(500, 540)))            # 40 个新 token，会触发 LRU 淘汰
    print("缓存 token 数:", cache.size, "(容量 64)")


if __name__ == "__main__":
    demo()
