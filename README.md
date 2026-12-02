# Cache Simulator for a 16-bit CPU

A two-level cache hierarchy simulator with a Tkinter GUI, built as a Computer
Organization & Architecture (COA) project in Semester 2. Each memory access is
decoded into its address fields and traced through L1, a victim cache, L2 and
main memory, with the result of every lookup shown step by step.

## Cache hierarchy

| Level | Size | Organization | Replacement |
|---|---|---|---|
| L1 | 8 KB, 128 lines × 64 B | Direct-mapped | — (displaced line moves to the victim cache) |
| Victim cache | 4 lines | Fully associative, holds lines evicted from L1 | LRU |
| L2 | 16 KB, 256 lines × 64 B | 4-way set-associative, 64 sets | LRU per set |
| Main memory | 64 KB | Word-addressed (4-byte words) | — |

### Address breakdown (16-bit address)

```
L1:  | tag (3) | line index (7) | byte offset (6) |
L2:  | tag (4) |  set index (6) | byte offset (6) |
```

### Access flow

1. **L1**: compare the stored tag at the line index. Match means an L1 hit.
2. **Victim cache**: on an L1 miss, search the victim cache. On a hit, the line is
   swapped back into L1 and the line it replaces moves into the victim cache.
3. **L2**: on a victim miss, look up the 4-way set; a hit refreshes that way's LRU position.
4. **Main memory**: on an L2 miss, the line is fetched and the set's least recently
   used way is evicted. The line is then filled into L1.

## Project structure

```
cache_sim.py              # Simulation core (no GUI): decoding, lookups, LRU, statistics
Final_Code_COA_Proj.py    # Tkinter GUI built on top of cache_sim.py
tests/test_cache_sim.py   # Unit tests for decoding, hits/misses, victim swaps and LRU
```

## Run

Requires Python 3 with Tkinter.

```bash
python Final_Code_COA_Proj.py
```

Type an address (decimal, `0x` hex or `0b` binary) and press **Access Address**,
or use **Random Access**. The GUI highlights the L1 line and L2 set that were
used, shows the tag, index and offset bits, logs each hit or miss, and keeps
running statistics (hits per level and overall hit rate).

**Example:** accessing `0x0000` and then `0x2000` (which map to the same L1 line)
causes a conflict miss. Accessing `0x0000` again is served from the victim cache
and swapped back into L1.

## Tests

```bash
python -m unittest discover -s tests -v
```

The tests check address decoding, cold misses, spatial locality within a line,
conflict misses served by the victim cache, LRU eviction in the victim cache and
in L2, and hit-rate statistics.
