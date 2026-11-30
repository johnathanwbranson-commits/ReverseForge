"""Compatibility launcher; implementation lives in src/reverseforge_app."""
import sys
from pathlib import Path
if not getattr(sys,"frozen",False):
    sys.path.insert(0,str(Path(__file__).resolve().parent/"src"))
from reverseforge_app.ui.app import main
from reverseforge_app.ui.app import Forge
if __name__=="__main__":
    sys.exit(main())
