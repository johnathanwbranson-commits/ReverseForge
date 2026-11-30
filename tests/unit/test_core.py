"""Offline unit tests: no external engines, private artifacts or network."""
import hashlib, os, tempfile, threading, unittest, zipfile
from pathlib import Path
WORK=tempfile.TemporaryDirectory()
os.environ["REVERSEFORGE_WORKSPACE"]=WORK.name
from reverseforge_app.core import engine as E
from reverseforge_app.core import monitor as M
from reverseforge_app.core import performance as P

class CoreTests(unittest.TestCase):
    def test_fingerprint(self):
        p=Path(WORK.name)/"fixture.dat"
        raw=b"ReverseForge test fixture"*100
        p.write_bytes(raw)
        info=E.fingerprint(p)
        self.assertEqual(info["size"],len(raw))
        self.assertEqual(info["sha256"],hashlib.sha256(raw).hexdigest())

    def test_archive_inventory(self):
        p=Path(WORK.name)/"fixture.zip"
        with zipfile.ZipFile(p,"w") as z:z.writestr("example.txt","hello")
        self.assertIn("example.txt",E.archive_inventory(p))

    def test_resource_budget(self):
        hw={"logical":4,"physical":2,"total_mb":16384,"available_mb":8000}
        self.assertEqual(P.budget({"mode":"eco"},hw)["workers"],1)
        self.assertEqual(P.budget({"mode":"performance"},hw)["cpu"],4)
        self.assertEqual(P.budget({"mode":"performance","parallel":False},hw)["workers"],1)
        self.assertLessEqual(P.budget({"mode":"custom","cpu":999,"heap_mb":99999,"workers":999},hw)["cpu"],4)

    def test_parallel_and_cancel(self):
        parent=M.Job("test")
        barrier=threading.Barrier(2)
        def work():
            barrier.wait(timeout=10)
            self.assertIs(M.current().cancel,parent.cancel)
            return "ok"
        results=P.parallel([("a",work),("b",work)],2,parent)
        self.assertEqual(results,{"a":("PASS","ok"),"b":("PASS","ok")})
        parent.cancel.set()
        self.assertEqual(P.parallel([("c",lambda:self.fail("cancelled job executed"))],1,parent)["c"][0],"CANCELLED")

if __name__=="__main__":unittest.main()
