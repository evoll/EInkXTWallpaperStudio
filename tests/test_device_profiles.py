import sys
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from xtwallpaper.engine import DEVICE_PROFILES


class DeviceProfileTests(unittest.TestCase):
    def test_metalio_portrait_profiles(self):
        self.assertEqual(DEVICE_PROFILES["Metalio E-Ink 4 (480×800)"], (480, 800))
        self.assertEqual(DEVICE_PROFILES["Metalio E-Ink 4 Plus (684×1216)"], (684, 1216))

    def test_x4_classic_and_pro_share_one_profile(self):
        self.assertEqual(DEVICE_PROFILES["Xteink X4 Classic / Pro (480×800)"], (480, 800))
        self.assertNotIn("Xteink X4 Classic (480×800)", DEVICE_PROFILES)
        self.assertNotIn("Xteink X4 Pro (480×800)", DEVICE_PROFILES)


if __name__ == "__main__":
    unittest.main()
