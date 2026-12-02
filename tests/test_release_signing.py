import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from windows_signing import WindowsSigner


class WindowsSignerTests(unittest.TestCase):
    def test_signing_is_explicit(self):
        self.assertIsNone(WindowsSigner.from_environment({}))
        with self.assertRaises(ValueError):
            WindowsSigner.from_environment({"REVERSEFORGE_SIGNING": "guess"})

    def test_certificate_needs_explicit_thumbprint(self):
        with self.assertRaises(ValueError):
            WindowsSigner.from_environment({"REVERSEFORGE_SIGNING": "certificate"})
        with patch("windows_signing.shutil.which", return_value=None), self.assertRaises(RuntimeError):
            WindowsSigner.from_environment({
                "REVERSEFORGE_SIGNING": "certificate", "REVERSEFORGE_CERT_THUMBPRINT": "A" * 40,
            })

    def test_artifact_paths_and_inno_quoting(self):
        with tempfile.TemporaryDirectory(prefix="reverse forge ") as directory:
            tool, dlib, metadata = (Path(directory) / name for name in ("SignTool.exe", "sign.dll", "account$info.json"))
            for path in (tool, dlib, metadata):
                path.touch()
            signer = WindowsSigner.from_environment({
                "REVERSEFORGE_SIGNING": "artifact", "REVERSEFORGE_SIGNTOOL": str(tool),
                "REVERSEFORGE_SIGNING_DLIB": str(dlib), "REVERSEFORGE_SIGNING_METADATA": str(metadata),
            })
            self.assertEqual(signer.command()[-4:], ["/dlib", str(dlib.resolve()), "/dmdf", str(metadata.resolve())])
            flags = signer.inno_options()
            self.assertIn("/DReverseForgeSign", flags)
            self.assertIn("account$$info.json$q", flags[1])
            self.assertTrue(flags[1].endswith(" $f"))

    def test_signing_verifies_and_fails_closed(self):
        signer = WindowsSigner("SignTool.exe", ("/sha1", "1" * 40))
        with tempfile.TemporaryDirectory() as directory, patch("windows_signing.subprocess.run") as run:
            exe = Path(directory) / "test.exe"
            exe.touch()
            signer.sign(exe)
            self.assertEqual(run.call_args_list[0].args[0][1], "sign")
            self.assertEqual(run.call_args_list[1].args[0][1:], ["verify", "/pa", "/all", "/tw", str(exe)])
            self.assertTrue(all(call.kwargs["check"] for call in run.call_args_list))
            self.assertRaises(FileNotFoundError, signer.sign, exe.with_name("missing.exe"))
