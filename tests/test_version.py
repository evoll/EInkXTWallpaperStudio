import ast
import sys
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from xtwallpaper import __version__


def read_app_version():
    main_path = Path(__file__).resolve().parents[1] / "src" / "xtwallpaper" / "main.py"
    tree = ast.parse(main_path.read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id == "APP_VERSION"
            for target in node.targets
        ):
            return ast.literal_eval(node.value)
    raise AssertionError("APP_VERSION assignment was not found")


class VersionTests(unittest.TestCase):
    def test_application_and_package_versions_match(self):
        self.assertEqual(read_app_version(), __version__)


if __name__ == "__main__":
    unittest.main()
