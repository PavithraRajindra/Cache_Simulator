"""
Core logic for a two-level cache simulator for a 16-bit CPU.

Hierarchy (all lines are 64 bytes):
  - L1:  8 KB, direct-mapped, 128 lines   -> address = tag(3) | index(7) | offset(6)
  - Victim cache: 4 entries, fully associative, LRU; holds lines evicted from L1
  - L2: 16 KB, 4-way set-associative, 64 sets, LRU -> address = tag(4) | set(6) | offset(6)
  - Main memory: 64 KB, word-addressed (4-byte words)

Caches store tags (block identifiers), never data values, so hit/miss
decisions are made purely by tag comparison.
"""

CPU_ADDRESS_BITS = 16
MAIN_MEMORY_SIZE = 64 * 1024  # 64 KB
WORD_SIZE = 4  # bytes
LINE_SIZE = 64  # bytes, shared by L1 and L2

L1_CACHE_SIZE = 8 * 1024  # 8 KB
L1_CACHE_LINES = L1_CACHE_SIZE // LINE_SIZE  # 128 lines
L1_VICTIM_CACHE_LINES = 4

L2_CACHE_SIZE = 16 * 1024  # 16 KB
L2_CACHE_LINES = L2_CACHE_SIZE // LINE_SIZE  # 256 lines
L2_WAYS = 4
L2_SETS = L2_CACHE_LINES // L2_WAYS  # 64 sets

OFFSET_BITS = (LINE_SIZE - 1).bit_length()  # 6
L1_INDEX_BITS = (L1_CACHE_LINES - 1).bit_length()  # 7
L1_TAG_BITS = CPU_ADDRESS_BITS - L1_INDEX_BITS - OFFSET_BITS  # 3
L2_SET_BITS = (L2_SETS - 1).bit_length()  # 6
L2_TAG_BITS = CPU_ADDRESS_BITS - L2_SET_BITS - OFFSET_BITS  # 4


def decode_l1(address):
    """Split an address into (tag, line index, byte offset) for L1."""
    offset = address & (LINE_SIZE - 1)
    index = (address >> OFFSET_BITS) & (L1_CACHE_LINES - 1)
    tag = address >> (OFFSET_BITS + L1_INDEX_BITS)
    return tag, index, offset


def decode_l2(address):
    """Split an address into (tag, set index, byte offset) for L2."""
    offset = address & (LINE_SIZE - 1)
    set_index = (address >> OFFSET_BITS) & (L2_SETS - 1)
    tag = address >> (OFFSET_BITS + L2_SET_BITS)
    return tag, set_index, offset


class CacheSimulator:
    def __init__(self):
        # Main memory holds one value per word; value = word index (deterministic)
        self.main_memory = list(range(MAIN_MEMORY_SIZE // WORD_SIZE))
        self.reset()

    def reset(self):
        # L1: one tag per line (None = invalid)
        self.l1 = [None] * L1_CACHE_LINES
        # Victim cache: list of block numbers, index 0 = most recently used
        self.victim = []
        # L2: per set, a list of tags ordered from most to least recently used
        self.l2 = [[] for _ in range(L2_SETS)]
        self.stats = {
            "accesses": 0,
            "l1_hits": 0,
            "victim_hits": 0,
            "l2_hits": 0,
            "memory_accesses": 0,
        }

    # ---------------------------------------------------------------- helpers
    @staticmethod
    def _block(address):
        return address >> OFFSET_BITS

    def _l1_block_at(self, index):
        tag = self.l1[index]
        if tag is None:
            return None
        return (tag << L1_INDEX_BITS) | index

    def _victim_insert(self, block):
        """Insert an evicted L1 block as MRU; evict the LRU entry if full."""
        evicted = None
        if block in self.victim:
            self.victim.remove(block)
        elif len(self.victim) == L1_VICTIM_CACHE_LINES:
            evicted = self.victim.pop()  # LRU is at the end
        self.victim.insert(0, block)
        return evicted

    def _l2_access(self, address):
        """Look up L2; on a miss, fill from memory evicting the set's LRU way."""
        tag, set_index, _ = decode_l2(address)
        ways = self.l2[set_index]
        if tag in ways:
            ways.remove(tag)
            ways.insert(0, tag)  # move to MRU
            return True, None
        evicted = None
        if len(ways) == L2_WAYS:
            evicted = ways.pop()  # LRU way
        ways.insert(0, tag)
        return False, evicted

    def _fill_l1(self, address):
        """Place the block in L1; the displaced block (if any) moves to the victim cache."""
        tag, index, _ = decode_l1(address)
        displaced = self._l1_block_at(index)
        self.l1[index] = tag
        if displaced is not None:
            self._victim_insert(displaced)
        return displaced

    # ------------------------------------------------------------------ access
    def access(self, address):
        """Simulate one memory read. Returns a dict describing what happened."""
        if not 0 <= address < MAIN_MEMORY_SIZE:
            raise ValueError(f"address {address} outside 0..{MAIN_MEMORY_SIZE - 1}")

        self.stats["accesses"] += 1
        l1_tag, l1_index, offset = decode_l1(address)
        l2_tag, l2_set, _ = decode_l2(address)
        block = self._block(address)
        data = self.main_memory[address // WORD_SIZE]
        result = {
            "address": address,
            "l1_tag": l1_tag, "l1_index": l1_index, "offset": offset,
            "l2_tag": l2_tag, "l2_set": l2_set,
            "data": data, "events": [],
        }

        # 1. L1 lookup (direct-mapped)
        if self.l1[l1_index] == l1_tag:
            self.stats["l1_hits"] += 1
            result["level"] = "L1"
            result["events"].append("L1 hit")
            return result
        result["events"].append("L1 miss")

        # 2. Victim cache lookup: on a hit, swap the line back into L1
        if block in self.victim:
            self.victim.remove(block)
            self.stats["victim_hits"] += 1
            displaced = self._fill_l1(address)
            result["level"] = "Victim"
            result["events"].append("Victim cache hit (swapped into L1)")
            if displaced is not None:
                result["events"].append(f"L1 block {displaced} moved to victim cache")
            return result
        result["events"].append("Victim cache miss")

        # 3. L2 lookup (4-way set-associative, LRU)
        l2_hit, l2_evicted = self._l2_access(address)
        if l2_hit:
            self.stats["l2_hits"] += 1
            result["level"] = "L2"
            result["events"].append("L2 hit")
        else:
            self.stats["memory_accesses"] += 1
            result["level"] = "Memory"
            result["events"].append("L2 miss - fetched from main memory")
            if l2_evicted is not None:
                result["events"].append(f"L2 set {l2_set}: evicted LRU tag {l2_evicted}")

        # 4. Fill L1 (displaced line goes to the victim cache)
        displaced = self._fill_l1(address)
        if displaced is not None:
            result["events"].append(f"L1 block {displaced} moved to victim cache")
        return result

    def hit_rate(self):
        n = self.stats["accesses"]
        if n == 0:
            return 0.0
        hits = self.stats["l1_hits"] + self.stats["victim_hits"] + self.stats["l2_hits"]
        return hits / n
