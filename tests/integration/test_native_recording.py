"""Run a synthetic WinForms target; no user files or installed targets changed."""
import base64,json,os,sys,subprocess,tempfile,time,zipfile
from pathlib import Path
from unittest.mock import patch
with tempfile.TemporaryDirectory(prefix="RF-native-test-") as td:
    root=Path(td);os.environ["REVERSEFORGE_WORKSPACE"]=str(root/"workspace")
    from reverseforge_app.core import native_runtime as R, native_specification as S
    from reverseforge_app.ui.app import Forge
    from reverseforge_app.ui.native_workspace import combined
    import psutil
    folder=root/"recording";folder.mkdir();fixtures=folder/"fixtures";fixtures.mkdir()
    # Test-only window creates a synthetic output when the test signals a marker.
    q=lambda p:"'"+str(p).replace("'","''")+"'"
    script=r"""
$ErrorActionPreference="Stop"
Add-Type -AssemblyName System.Windows.Forms,System.Drawing
$f=New-Object Windows.Forms.Form;$f.Text='RF Synthetic Test';$f.Size=[Drawing.Size]::new(360,180)
$b=New-Object Windows.Forms.Button;$b.Text='Create fixture';$b.Location=[Drawing.Point]::new(20,20);$b.Size=[Drawing.Size]::new(140,40);$f.Controls.Add($b)
$l=New-Object Windows.Forms.Label;$l.Text='Ready';$l.Location=[Drawing.Point]::new(20,80);$f.Controls.Add($l)
$t=New-Object Windows.Forms.Timer;$t.Interval=150
$t.Add_Tick({if(Test-Path -LiteralPath SIGNAL){[IO.File]::WriteAllText(OUTPUT,'synthetic output');$b.Enabled=$false;$l.Text='Done';$t.Stop()}})
$f.Add_Shown({[IO.File]::WriteAllText(READY,'ready');$t.Start()});[void]$f.ShowDialog()
""".replace("SIGNAL",q(root/"signal")).replace("OUTPUT",q(fixtures/"sample.txt")).replace("READY",q(root/"ready"))
    exe=Path(os.environ["SystemRoot"])/"System32/WindowsPowerShell/v1.0/powershell.exe"
    proc=subprocess.Popen([str(exe),"-NoProfile","-STA","-EncodedCommand",base64.b64encode(script.encode("utf-16le")).decode()],creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0),stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    try:
        end=time.monotonic()+15
        while not (root/"ready").exists() and time.monotonic()<end:time.sleep(.1)
        if not (root/"ready").exists():
            proc.terminate();out,err=proc.communicate(timeout=5);raise AssertionError("Fixture startup: "+err.decode("utf-8","replace")[-3000:])
        target=Path(psutil.Process(proc.pid).exe())
        rec=R.Recorder(target,proc.pid,folder,True)
        spec=S.write(folder,{"templates":[{"type":"menu","id":1,"language":1033,"tree":[{"label":"Create fixture","id":1}]}]},rec.sha)
        assert rec.sample(True) is not None
        assert rec.samples[0]["ui"]["status"]=="observed",rec.samples[0]["ui"]
        rec.begin(spec["records"][0]["id"],"Create fixture")
        (root/"signal").write_text("go")
        end=time.monotonic()+8
        while not (fixtures/"sample.txt").exists() and time.monotonic()<end:time.sleep(.1)
        assert (fixtures/"sample.txt").exists()
        rec.sample();a=rec.end("observed success")
        assert a["fixture_delta"]["added"]==1,a
        data=rec.finish();assert data["target_file_unchanged"] and data["loaded_image_names"]
        assert "synthetic output" not in json.dumps(data) and "sample.txt" not in json.dumps(data)
        assert combined(folder,spec,data)["linked_candidates"]==1
        assert proc.poll() is None,"recorder must not terminate target"
        sys.argv.append("--smoke");app=Forge();app.update();w=app.open_native();app.update()
        assert w.winfo_exists();w.target.set(str(target));w.find();assert str(proc.pid) in [str(x) for x in w.pids["values"]]
        w.close();app.destroy()
        print("PASS real WinForms UI structure, process and module snapshots, synthetic file delta, manual action link, combined package, desktop workspace")
        print("Samples",len(data["samples"]),"loaded images",len(data["loaded_image_names"]),"UI controls",len(data["samples"][0]["ui"]["controls"]),"errors",data["errors"])
    finally:
        # Terminate only our own synthetic fixture, not a user target.
        proc.terminate();proc.wait(timeout=10)
