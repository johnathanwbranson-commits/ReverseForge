import unittest
from pathlib import Path
from reverseforge_app.core import engine as E
class LayoutTests(unittest.TestCase):
    def test_version_and_resources(self):
        package=Path(E.__file__).resolve().parents[1]
        self.assertEqual(E.VERSION,(package/"VERSION").read_text().strip())
        for name in ("reverseforge.ico","ReverseForgeInventory.java","web_ast.cjs"):
            self.assertTrue((E.RESOURCES/name).is_file(),name)
        self.assertEqual(E.ROOT,package.parents[1])
