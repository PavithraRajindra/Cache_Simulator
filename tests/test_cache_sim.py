import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from cache_sim import (  # noqa: E402
    CacheSimulator, decode_l1, decode_l2,
    L1_CACHE_SIZE, L2_SETS, LINE_SIZE, L1_VICTIM_CACHE_LINES,
)


class TestAddressDecoding(unittest.TestCase):
    def test_l1_fields(self):
        # 0b101_0000011_000101 -> tag 5, index 3, offset 5
        address = (5 << 13) | (3 << 6) | 5
        self.assertEqual(decode_l1(address), (5, 3, 5))

    def test_l2_fields(self):
        # 0b1010_000011_000101 -> tag 10, set 3, offset 5
        address = (10 << 12) | (3 << 6) | 5
        self.assertEqual(decode_l2(address), (10, 3, 5))

    def test_extremes(self):
        self.assertEqual(decode_l1(0), (0, 0, 0))
        self.assertEqual(decode_l1(0xFFFF), (7, 127, 63))
        self.assertEqual(decode_l2(0xFFFF), (15, 63, 63))


class TestHierarchy(unittest.TestCase):
    def setUp(self):
        self.sim = CacheSimulator()

    def test_cold_miss_then_l1_hit(self):
        self.assertEqual(self.sim.access(0x1234)["level"], "Memory")
        self.assertEqual(self.sim.access(0x1234)["level"], "L1")

    def test_same_line_spatial_locality(self):
        self.sim.access(0x0040)
        # Any byte within the same 64-byte line hits in L1
        self.assertEqual(self.sim.access(0x0040 + LINE_SIZE - 1)["level"], "L1")

    def test_conflict_goes_to_victim_cache_and_back(self):
        a = 0x0000
        b = a + L1_CACHE_SIZE  # same L1 index, different tag
        self.sim.access(a)
        self.sim.access(b)  # evicts a from L1 into the victim cache
        self.assertIn(a >> 6, self.sim.victim)
        r = self.sim.access(a)
        self.assertEqual(r["level"], "Victim")
        # After the swap, b is now in the victim cache
        self.assertIn(b >> 6, self.sim.victim)
        self.assertEqual(self.sim.access(a)["level"], "L1")

    def test_victim_cache_lru_eviction(self):
        base = 0x0000
        # Six blocks that all map to L1 index 0; each new one displaces the previous
        addrs = [base + i * L1_CACHE_SIZE for i in range(L1_VICTIM_CACHE_LINES + 2)]
        for a in addrs:
            self.sim.access(a)
        # Victim holds the 4 most recently displaced blocks; the oldest was evicted
        self.assertEqual(len(self.sim.victim), L1_VICTIM_CACHE_LINES)
        self.assertNotIn(addrs[0] >> 6, self.sim.victim)

    def test_l2_lru_eviction(self):
        stride = L2_SETS * LINE_SIZE  # same L2 set, different tags
        a, b, c, d, e = (i * stride for i in range(5))
        for x in (a, b, c, d):
            self.sim.access(x)
        # Touch a so that b becomes the least recently used way
        self.sim._l2_access(a)
        self.sim._l2_access(e)  # set is full: must evict b, not a
        set0 = self.sim.l2[0]
        self.assertIn(a >> 12, set0)
        self.assertNotIn(b >> 12, set0)
        self.assertEqual(len(set0), 4)

    def test_l2_hit_after_l1_and_victim_evictions(self):
        a = 0x0000
        self.sim.access(a)
        self.sim.access(a + L1_CACHE_SIZE)  # displaces a from L1 into the victim cache
        # Flush a out of the victim cache using conflicts on a different L1 line
        # (L1 index 1 / L2 set 1), so a's L2 set is left untouched
        x = LINE_SIZE
        for i in range(L1_VICTIM_CACHE_LINES + 1):
            self.sim.access(x + i * L1_CACHE_SIZE)
        self.assertNotIn(a >> 6, self.sim.victim)
        self.assertEqual(self.sim.access(a)["level"], "L2")

    def test_data_comes_from_memory_not_random(self):
        r = self.sim.access(0x0100)
        self.assertEqual(r["data"], 0x0100 // 4)

    def test_stats_and_hit_rate(self):
        for _ in range(4):
            self.sim.access(0x2000)
        self.assertEqual(self.sim.stats["accesses"], 4)
        self.assertEqual(self.sim.stats["memory_accesses"], 1)
        self.assertEqual(self.sim.stats["l1_hits"], 3)
        self.assertAlmostEqual(self.sim.hit_rate(), 0.75)

    def test_out_of_range_address(self):
        with self.assertRaises(ValueError):
            self.sim.access(0x10000)


if __name__ == "__main__":
    unittest.main()
