"""Opt-in Authenticode signing configuration for Windows release builds."""
import os
import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

TIMESTAMP = "http://timestamp.acs.microsoft.com"

@dataclass(frozen=True)
class WindowsSigner:
    tool: str
    identity: tuple[str, ...]

    @classmethod
    def from_environment(cls, env=None):
        env = os.environ if env is None else env
        mode = env.get("REVERSEFORGE_SIGNING", "").strip().lower()
        if not mode:
            return None
        if mode not in {"certificate", "artifact"}:
            raise ValueError("REVERSEFORGE_SIGNING must be certificate or artifact")
        if mode == "certificate":
            thumb = env.get("REVERSEFORGE_CERT_THUMBPRINT", "").replace(" ", "")
            if not re.fullmatch(r"[A-Fa-f0-9]{40}", thumb):
                raise ValueError("Set REVERSEFORGE_CERT_THUMBPRINT to the 40-digit signing certificate thumbprint")
            identity = ("/sha1", thumb)
        else:
            paths = [Path(env.get(key, "")) for key in
                     ("REVERSEFORGE_SIGNING_DLIB", "REVERSEFORGE_SIGNING_METADATA")]
            if not all(p.is_file() for p in paths):
                raise ValueError("Set REVERSEFORGE_SIGNING_DLIB and REVERSEFORGE_SIGNING_METADATA to existing files")
            identity = ("/dlib", str(paths[0].resolve()), "/dmdf", str(paths[1].resolve()))
        configured = env.get("REVERSEFORGE_SIGNTOOL")
        tool = str(Path(configured).resolve()) if configured and Path(configured).is_file() else (
            shutil.which("signtool.exe") if not configured else None)
        if not tool:
            raise RuntimeError("Install the Windows SDK or set REVERSEFORGE_SIGNTOOL to SignTool.exe")
        return cls(tool, identity)

    def command(self):
        return [self.tool, "sign", "/fd", "SHA256", "/tr", TIMESTAMP, "/td", "SHA256", *self.identity]

    def sign(self, path):
        path = Path(path)
        if not path.is_file():
            raise FileNotFoundError(path)
        subprocess.run([*self.command(), str(path)], check=True)
        self.verify(path)

    def verify(self, path):
        # /pa applies Authenticode trust policy; /tw warns on a missing timestamp.
        subprocess.run([self.tool, "verify", "/pa", "/all", "/tw", str(path)], check=True)

    def inno_options(self):
        # Inno expands $q to quotes, $$ to a literal dollar, and $f to its own quoted path.
        def quote(value):
            if any(char in value for char in '"\r\n'):
                raise ValueError("Signing command includes an invalid path")
            return "$q" + value.replace("$", "$$") + "$q"
        command = " ".join(quote(value) for value in self.command()) + " $f"
        return ("/DReverseForgeSign", "/SReverseForgeRelease=" + command)
