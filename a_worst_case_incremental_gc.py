import gc, resource, statistics, time

t = 0
ts = []
def _track(phase, info):
    global t
    if phase == "start":
        t = time.perf_counter_ns()
    else:
        d = time.perf_counter_ns() - t
        ts.append(d)
gc.callbacks.append(_track)

class Obj: pass

objs = []
for i in range(50_000_000):
    o = Obj()
    o.me = o
    objs.append(o)
    if i % 1_000 == 0:
      objs = []

p = statistics.quantiles(ts, n=100)

rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
print(
    f"gc runs: {len(ts):,}\n"
    f"max: {max(ts)/1e6:,.3f} ms\n"
    f"avg: {statistics.mean(ts)/1e3:,.1f} µs\n"
    f"stddev: {statistics.stdev(ts)/1e6:,.3f} ms\n"
    f"p99: {p[98]/1e6:,.3f} ms\n"
    f"max rss: {rss/1024:,.1f} MB"
)