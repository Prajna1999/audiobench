import gc, weakref

_in_gc=False
def _track(phase, info):
    global _in_gc

    _in_gc=phase =="start"

gc.callbacks.append(_track)


def watch(obj, label):
    weakref.finalize(obj,lambda:print(label, "freed by", "GC" if _in_gc else "refcount"))


class Obj:
    pass

o=Obj()
watch(o, "o")
del o

p=Obj()
p.me=p
watch(p, "p")

del p
gc.collect()