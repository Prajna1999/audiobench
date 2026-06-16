# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this repo is

A scratchpad for experimenting with CPython memory behavior, refcounting, and the cyclic GC — specifically motivated by an audio-bytes upload pipeline (base64 round-trip causing RSS growth). It is **not** an application or a library; it is a collection of standalone benchmark scripts, recorded results (`.txt`), pedagogical refcount demos, and full CPython source trees checked in for cross-version comparison.

## Layout (intent, not file list)

- `refcount{1..7}.py` — short, ordered teaching examples for `sys.getrefcount`, `weakref.finalize`, cycle detection. Read in numeric order; later files build on earlier ones.
- `a_best_case_incremental_gc.py` / `a_worst_case_incremental_gc.py` — micro-benchmarks of `gc.callbacks` pause times. Best case = no cycles (lots of empty lists). Worst case = many self-referential `Obj` instances. Both print gc-runs / avg / p99 / max pause and max RSS.
- `bench_audio_memory_mac.py` / `bench_audio_memory_linux.py` — simulate the real STT pipeline where `audio_bytes -> base64 str -> re-decoded bytes` keeps two copies alive. `SIMULATE_FIX=1` toggles the "one canonical bytes" path. Linux variant is the one that respects `MALLOC_ARENA_MAX` / `LD_PRELOAD=…libjemalloc.so.2`. Mac variant assumes `ru_maxrss` is bytes only on Darwin — the Linux script assumes KB.
- `*_3_12_13.txt`, `*_3_14_4.txt`, `*_3_14_5.txt`, `*_linux_3_12_arena_cap.txt`, `*_linux_3_12_ld_preload.txt` — recorded outputs. Filenames encode the interpreter version and allocator config used. Don't edit these by hand; regenerate by re-running the corresponding script with the matching interpreter/env.
- `cpython3.12.13/`, `cpython3.14.4/`, `cpython3.14.5/` — full CPython source trees, present so cross-version GC/allocator differences (esp. the 3.14 incremental GC) can be diffed and built locally. Treat as read-only reference unless explicitly asked to patch and rebuild.
- `Dockerfile` — `python:3.12-slim` + `libjemalloc2`, runs `bench_audio_memory_linux.py`. The intended workflow is to swap envs at `docker run` time to compare allocators.

## Running things

Scripts are zero-dep stdlib Python. Pick the interpreter explicitly — version *is* the experiment:

```
python3.12 a_worst_case_incremental_gc.py
python3.14 a_worst_case_incremental_gc.py
```

Audio-pipeline benchmark, Linux allocator sweep (mirrors the recorded `.txt` filenames):

```
python bench_audio_memory_linux.py                                          # baseline
MALLOC_ARENA_MAX=2 python bench_audio_memory_linux.py                       # arena cap
LD_PRELOAD=/usr/lib/x86_64-linux-gnu/libjemalloc.so.2 python bench_audio_memory_linux.py
SIMULATE_FIX=1 python bench_audio_memory_linux.py                           # "fixed" path
```

Dockerized form (Linux semantics on macOS host):

```
docker build -t audiobench .
docker run --rm audiobench
docker run --rm -e MALLOC_ARENA_MAX=2 audiobench
docker run --rm -e SIMULATE_FIX=1 audiobench
```

There is no test suite, no linter config, no build system. "Running a test" means running a script and comparing its stdout against the corresponding `.txt` file.

## Things worth knowing before editing

- The `a_best_case` / `a_worst_case` scripts allocate 50M objects. They are slow and memory-hungry by design — don't shrink the loop counts to "make them faster" without flagging it; the pause-time distribution is the point.
- `bench_audio_memory_mac.py` and `bench_audio_memory_linux.py` interpret `ru_maxrss` differently (bytes vs KB). If you unify them, preserve both interpretations behind an OS check rather than picking one.
- Recorded `.txt` results are the artifact of this repo. When changing a benchmark, regenerate the affected `.txt` files under every interpreter version named in their filenames, or note explicitly which were not refreshed.
