import time,sys,threading,tempfile,json
from pathlib import Path
from reverseforge_app.core import performance as P; from reverseforge_app.core import monitor as M; from reverseforge_app.core import engine as E
# Confirm two independent workers overlap, cancellation propagates, and worker caps.
h={"logical":4,"physical":2,"total_mb":16384,"available_mb":8000}
assert P.budget({"mode":"eco"},h)["workers"]==1
assert P.budget({"mode":"performance"},h)["cpu"]==4
assert P.budget({"mode":"custom","cpu":99,"heap_mb":99999,"workers":99},h)["cpu"]==4
assert P.budget({"mode":"performance","parallel":False},h)["workers"]==1
parent=M.Job("concurrency test")
barrier=threading.Barrier(2)
def probe():
    barrier.wait(timeout=5)
    time.sleep(.3)
    assert M.current().cancel is parent.cancel
    return "ok"
out=P.parallel([("a",probe),("b",probe)],2,parent)
assert all(v==("PASS","ok") for v in out.values()),out
parent.cancel.set()
assert P.parallel([("cancelled",lambda: (_ for _ in ()).throw(AssertionError("must not run")))],1,parent)["cancelled"][0]=="CANCELLED"
print("PASS resource budgets, actual concurrent execution and queued cancellation")
# GUI settings creation (do not persist test values).
from reverseforge_app.ui.app import Forge
app=Forge();app.update();app.performance_settings();app.update()
assert any(getattr(w,"title",lambda:"")()=="ReverseForge | Performance" for w in app.winfo_children() if isinstance(w,type(app)) or w.winfo_class()=="Toplevel")
app.destroy()
print("PASS performance settings window")
