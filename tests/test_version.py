import sys
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from xtwallpaper import __version__
from xtwallpaper.main import APP_VERSION


class VersionTests(unittest.TestCase):
    def test_application_and_package_versions_match(self):
        self.assertEqual(APP_VERSION, __version__)


if __name__ == "__main__":
    unittest.main()
