# bench_audio_memory.py
# Run with different env vars to compare allocators:
#   python bench_audio_memory.py                          # baseline
#   MALLOC_ARENA_MAX=2 python bench_audio_memory.py       # arena cap
#   LD_PRELOAD=/usr/lib/x86_64-linux-gnu/libjemalloc.so.2 python bench_audio_memory.py
#
# And toggle SIMULATE_FIX=1 to compare current code vs. the "one canonical bytes" fix.

import base64
import gc
import os
import resource
import sys
import time
import tracemalloc
from statistics import mean, quantiles

# --- Knobs ---
N_TASKS = 500
PAYLOAD_SIZES = [20_000, 120_000, 500_000]   # bytes; mirrors your real range
SIMULATE_FIX = os.environ.get("SIMULATE_FIX") == "1"

# --- Synthetic payload generator (deterministic, avoids network) ---
def make_audio_bytes(size: int) -> bytes:
    # Random-ish but cheap; the allocator doesn't care about content.
    return os.urandom(size)

# --- The two code paths ---
def task_current(audio_bytes: bytes) -> dict:
    """Mirrors your current STT URL-mode flow: bytes -> base64 -> still-alive base64 -> re-decode."""
    b64_str = base64.b64encode(audio_bytes).decode()       # (B)
    # Simulate query.input.content.value holding the base64 str
    query_value = b64_str
    # Simulate boto3 upload (just touches the bytes)
    _ = len(audio_bytes)
    # Simulate resolved_input_context re-decoding base64
    redecoded = base64.b64decode(query_value)              # (C)
    # Simulate provider call consuming the bytes
    _ = len(redecoded)
    return {"size": len(audio_bytes)}

def task_fixed(audio_bytes: bytes) -> dict:
    """One canonical bytes object, no re-encoding."""
    # Simulate boto3 upload
    _ = len(audio_bytes)
    # Provider call uses the same bytes directly
    _ = len(audio_bytes)
    return {"size": len(audio_bytes)}

task = task_fixed if SIMULATE_FIX else task_current

# --- Metrics ---
def rss_mb() -> float:
    # ru_maxrss is KB on Linux, bytes on macOS. Assume Linux for ECS.
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024

# --- Run ---
# start tracemalloc. This is related to peak py_heam_mem
tracemalloc.start()
gc.collect()
baseline_rss = rss_mb()
baseline_objs = len(gc.get_objects())
baseline_traced, _ = tracemalloc.get_traced_memory()

samples = []
gc_pause_ns = []
gc_t0 = [0]

def _gc_cb(phase, info):
    if phase == "start":
        gc_t0[0] = time.perf_counter_ns()
    else:
        gc_pause_ns.append(time.perf_counter_ns() - gc_t0[0])

gc.callbacks.append(_gc_cb)

for i in range(N_TASKS):
    size = PAYLOAD_SIZES[i % len(PAYLOAD_SIZES)]
    audio = make_audio_bytes(size)
    _ = task(audio)
    del audio

    # Sample every 25 iterations
    if i % 25 == 0:
        gc.collect()
        traced_now, traced_peak = tracemalloc.get_traced_memory()
        samples.append({
            "iter": i,
            "rss_mb": rss_mb(),
            "py_objects": len(gc.get_objects()),
            "py_heap_mb": traced_now / 1024 / 1024,
            "py_heap_peak_mb": traced_peak / 1024 / 1024,
        })
        tracemalloc.reset_peak()

gc.collect()
final = {
    "rss_mb": rss_mb(),
    "py_objects": len(gc.get_objects()),
    "py_heap_mb": tracemalloc.get_traced_memory()[0] / 1024 / 1024,
}

print(f"\n=== Config: SIMULATE_FIX={SIMULATE_FIX}, MALLOC_ARENA_MAX={os.environ.get('MALLOC_ARENA_MAX', 'default')}, LD_PRELOAD={os.environ.get('LD_PRELOAD', 'none')} ===")
print(f"\nBaseline (before loop):  RSS={baseline_rss:.1f} MB  objects={baseline_objs:,}  py_heap={baseline_traced/1024/1024:.2f} MB")
print(f"\nPer-25-task samples:")
print(f"{'iter':>6} {'RSS MB':>10} {'py_obj':>10} {'py_heap MB':>12} {'py_heap_peak MB':>10}")
for s in samples:
    print(f"{s['iter']:>6} {s['rss_mb']:>10.1f} {s['py_objects']:>10,} {s['py_heap_mb']:>12.2f} {s['py_heap_peak_mb']:>10.2f}")

print(f"\nFinal:  RSS={final['rss_mb']:.1f} MB  objects={final['py_objects']:,}  py_heap={final['py_heap_mb']:.2f} MB")
print(f"\nRSS growth: {final['rss_mb'] - baseline_rss:+.1f} MB")
print(f"Python heap growth: {final['py_heap_mb'] - baseline_traced/1024/1024:+.2f} MB")
print(f"Object count growth: {final['py_objects'] - baseline_objs:+,}")

if gc_pause_ns:
    q = quantiles(gc_pause_ns, n=100)
    print(f"\nGC runs: {len(gc_pause_ns):,}")
    print(f"  avg pause: {mean(gc_pause_ns)/1e3:.1f} µs")
    print(f"  p99 pause: {q[98]/1e6:.3f} ms")
    print(f"  max pause: {max(gc_pause_ns)/1e6:.3f} ms")