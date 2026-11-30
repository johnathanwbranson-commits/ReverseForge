"""Run offline tests, optionally all local browser/desktop fixtures."""
import os,sys,subprocess,argparse
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
    p=argparse.ArgumentParser();p.add_argument("--integration",action="store_true");a=p.parse_args()
    env=dict(os.environ,PYTHONPATH=str(ROOT/"src")+os.pathsep+os.environ.get("PYTHONPATH",""))
    subprocess.run([sys.executable,"-m","unittest","discover","-s","tests","-v"],cwd=ROOT,env=env,check=True)
    if a.integration:
        for path in sorted((ROOT/"tests/integration").glob("test_*.py")):
            print("Running",path.name,flush=True)
            subprocess.run([sys.executable,str(path)],cwd=ROOT,env=env,check=True)
if __name__=="__main__":main()
