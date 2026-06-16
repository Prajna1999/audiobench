import sys, weakref

class Obj:
    pass

a=Obj()
weakref.finalize(a,print, "freeing "+hex(id(a)) )

print("a memory", hex(id(a)))

print(sys.getrefcount(a))

b=a

print("b memory", hex(id(b)))

print(sys.getrefcount(a))
print(sys.getrefcount(b))


del b
print(sys.getrefcount(a))

del a 