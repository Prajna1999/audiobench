import sys, weakref

class Obj: pass

a = Obj() # 1 reference to Obj()
i = id(a)
a.me = weakref.ref(a) # still 1 reference to Obj()

assert any(id(o) == i for o in sys.getobjects(0))

del a # 1 reference to Obj()

assert not any(id(o) == i for o in sys.getobjects(0))