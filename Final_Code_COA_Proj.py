# ==================================================================================================
# Program to implement cache simulator for a 16-bit CPU with a 2-level Cache system and main memory
# GUI front end; the cache logic lives in cache_sim.py (unit-tested in tests/)
# ==================================================================================================
import tkinter as tk
import random

from cache_sim import (
    CacheSimulator, MAIN_MEMORY_SIZE, WORD_SIZE,
    L1_CACHE_LINES, L1_VICTIM_CACHE_LINES, L2_SETS, L2_WAYS,
    L1_TAG_BITS, L1_INDEX_BITS, OFFSET_BITS, L2_TAG_BITS, L2_SET_BITS,
)

sim = CacheSimulator()

# Initialize tkinter window
window = tk.Tk()
window.title("Cache Mapping Simulator")
window.configure(bg="#333333")


#____________________________CPU_GUI______________________________________________
# Create CPU cpu_frame with canvas
cpu_frame = tk.Frame(window, bg="pink", bd=0, relief="flat")
cpu_frame.grid(row=1, column=0, padx=10, pady=10)
label = tk.Label(cpu_frame, text="CPU", font=("Helvetica", 10, "bold"), bg="#333333", fg="pink")
label.grid(row=0, column=0, padx=10, pady=5)
canvas = tk.Canvas(cpu_frame, width=200, height=100, bg="pink", bd=0, highlightthickness=0)
canvas.grid(row=1, column=0, padx=5, pady=5)

#____________________________CACHE_GUI_HELPERS____________________________________
def make_cache_box(title, column, height, width=24):
    tk.Label(window, text=title, font=("Helvetica", 10, "bold"), bg="#333333", fg="white") \
        .grid(row=0, column=column, padx=10, pady=5, sticky="w")
    box = tk.Text(window, height=height, width=width, bg="light blue")
    box.grid(row=1, column=column, padx=10, pady=10)
    box.tag_config("current", background="yellow")
    return box

def fill_box(box, lines, highlight=None):
    box.delete('1.0', tk.END)
    for i, text in enumerate(lines):
        box.insert(tk.END, text + '\n', "current" if i == highlight else ())
    if highlight is not None:
        box.see(f"{highlight + 1}.0")

l1_cache_text = make_cache_box("L1 Cache (direct-mapped)", 1, 20)
victim_cache_text = make_cache_box("Victim Cache (LRU)", 2, 7)
l2_cache_text = make_cache_box("L2 Cache (4-way, LRU)", 3, 20, width=30)
main_memory_text = make_cache_box("Main Memory", 4, 20, width=30)

def update_l1_cache_display(highlight=None):
    lines = []
    for i, tag in enumerate(sim.l1):
        lines.append(f"Line {i}: " + ("Empty" if tag is None else f"tag {tag:0{L1_TAG_BITS}b}"))
    fill_box(l1_cache_text, lines, highlight)

def update_victim_cache_display():
    lines = []
    for i in range(L1_VICTIM_CACHE_LINES):
        if i < len(sim.victim):
            lines.append(f"{'MRU' if i == 0 else 'Line'} {i}: block {sim.victim[i]}")
        else:
            lines.append(f"Line {i}: Empty")
    fill_box(victim_cache_text, lines)

def update_l2_cache_display(highlight_set=None):
    lines = []
    for s in range(L2_SETS):
        ways = sim.l2[s]  # ordered MRU -> LRU
        for w in range(L2_WAYS):
            text = f"Set {s} Way {w}: " + (f"tag {ways[w]:0{L2_TAG_BITS}b}" if w < len(ways) else "Empty")
            lines.append(text)
    fill_box(l2_cache_text, lines, None if highlight_set is None else highlight_set * L2_WAYS)

# Display main memory words (address in binary : value)
for i in range(MAIN_MEMORY_SIZE // WORD_SIZE):
    main_memory_text.insert(tk.END, f"{i * WORD_SIZE:016b}: {sim.main_memory[i]}\n")

update_l1_cache_display()
update_victim_cache_display()
update_l2_cache_display()

#_____________________________BITS_GUI__________________________________________
# Create text box to display the physical address
address_label = tk.Label(window, text="Physical Address: ", fg="#FFFFFF", bg="#333333")
address_label.grid(row=1, column=0, padx=55, pady=3, sticky="w")

physical_address_var = tk.StringVar()
address_display_label = tk.Label(cpu_frame, textvariable=physical_address_var, fg="#FFFFFF", bg="#333333")
address_display_label.grid(row=1, column=0, padx=45, pady=10, sticky="w")

def make_field(text, row):
    tk.Label(window, text=text, fg="#FFFFFF", bg="#333333").grid(row=row, column=0, padx=10, pady=5, sticky="w")
    var = tk.StringVar()
    tk.Label(window, textvariable=var, fg="#FFFFFF", bg="#333333").grid(row=row, column=1, padx=10, pady=5, sticky="w")
    return var

tag_bits_var = make_field(f"L1 Tag Bits ({L1_TAG_BITS}): ", 3)
line_number_var = make_field(f"L1 Line Bits ({L1_INDEX_BITS}): ", 4)
bit_offset_var = make_field(f"Byte Offset ({OFFSET_BITS}): ", 5)
l2_fields_var = make_field(f"L2 Tag ({L2_TAG_BITS}) / Set ({L2_SET_BITS}): ", 6)
stats_var = make_field("Statistics: ", 7)

# Create cache result text box
cache_result_text = tk.Text(window, height=6, width=60)
cache_result_text.grid(row=8, column=0, columnspan=5, padx=10, pady=(0, 10))
cache_result_text.tag_config("hit", background="green", foreground="white")
cache_result_text.tag_config("miss", background="red", foreground="white")
cache_result_text.tag_config("info", foreground="#333333")

#_____________________________ACCESS_LOGIC__________________________________________
def show_result(r):
    physical_address_var.set(f"{r['address']:016b}")
    tag_bits_var.set(f"{r['l1_tag']:0{L1_TAG_BITS}b}")
    line_number_var.set(f"{r['l1_index']:0{L1_INDEX_BITS}b}  (line {r['l1_index']})")
    bit_offset_var.set(f"{r['offset']:0{OFFSET_BITS}b}")
    l2_fields_var.set(f"{r['l2_tag']:0{L2_TAG_BITS}b} / {r['l2_set']:0{L2_SET_BITS}b}  (set {r['l2_set']})")

    cache_result_text.delete(1.0, tk.END)
    cache_result_text.insert(tk.END, f"Address 0x{r['address']:04X} -> served from {r['level']}, data = {r['data']}\n", "info")
    for event in r["events"]:
        style = "hit" if "hit" in event else ("miss" if "miss" in event else "info")
        cache_result_text.insert(tk.END, event + "\n", style)

    s = sim.stats
    stats_var.set(f"{s['accesses']} accesses | L1 {s['l1_hits']} | Victim {s['victim_hits']} | "
                  f"L2 {s['l2_hits']} | Memory {s['memory_accesses']} | hit rate {sim.hit_rate():.0%}")

    update_l1_cache_display(r["l1_index"])
    update_victim_cache_display()
    update_l2_cache_display(r["l2_set"])

def access_memory(address=None):
    if address is None:
        address = random.randint(0, MAIN_MEMORY_SIZE - 1)  # random address from dummy processor
    show_result(sim.access(address))

def access_entered_address():
    text = address_entry.get().strip()
    try:
        address = int(text, 0)  # accepts decimal, 0x.. hex or 0b.. binary
        if not 0 <= address < MAIN_MEMORY_SIZE:
            raise ValueError
    except ValueError:
        cache_result_text.delete(1.0, tk.END)
        cache_result_text.insert(tk.END, f"Enter an address between 0 and 0x{MAIN_MEMORY_SIZE - 1:04X}\n", "miss")
        return
    access_memory(address)

def reset_caches():
    sim.reset()
    cache_result_text.delete(1.0, tk.END)
    stats_var.set("")
    update_l1_cache_display()
    update_victim_cache_display()
    update_l2_cache_display()

controls = tk.Frame(window, bg="#333333")
controls.grid(row=9, column=0, columnspan=5, padx=10, pady=(0, 10))
tk.Label(controls, text="Address (e.g. 0x1A40):", fg="#FFFFFF", bg="#333333").pack(side="left", padx=5)
address_entry = tk.Entry(controls, width=10)
address_entry.pack(side="left", padx=5)
address_entry.bind("<Return>", lambda _event: access_entered_address())
tk.Button(controls, text="Access Address", command=access_entered_address, bg="light green", fg="#333333",
          bd=0, padx=10, pady=5).pack(side="left", padx=5)
tk.Button(controls, text="Random Access", command=access_memory, bg="light green", fg="#333333",
          bd=0, padx=10, pady=5).pack(side="left", padx=5)
tk.Button(controls, text="Reset", command=reset_caches, bg="#dddddd", fg="#333333",
          bd=0, padx=10, pady=5).pack(side="left", padx=5)


# Start the tkinter event loop
window.mainloop()
