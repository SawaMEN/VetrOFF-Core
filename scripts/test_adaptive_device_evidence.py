import importlib.util
from pathlib import Path
import unittest


spec = importlib.util.spec_from_file_location(
    "device_evidence", Path(__file__).with_name("verify-adaptive-device-evidence.py")
)
evidence = importlib.util.module_from_spec(spec)
spec.loader.exec_module(evidence)


class DeviceEvidenceTest(unittest.TestCase):
    def setUp(self):
        self.platform = "macos-arm64"
        self.core = "a" * 40
        self.app = "b" * 40
        common = {"platform": self.platform, "coreRevision": self.core, "appRevision": self.app}
        self.lifecycle = {**common, "checks": dict.fromkeys(evidence.LIFECYCLE_CHECKS[self.platform], True)}
        self.manual = {**common, "checks": dict.fromkeys(evidence.MANUAL_CHECKS, True)}
        self.connectivity = {
            "expectedHTTPStatus": 204, "wrongResolverStoppedAtDNS": True,
            "reachableBefore": ["ip4"], "reachableAfter": ["ip4", "ip6"],
        }

    def validate(self):
        return evidence.validate_device(
            self.platform, self.lifecycle, self.connectivity, self.manual, self.core, self.app
        )

    def test_accepts_matching_evidence_and_omits_raw_metadata(self):
        self.connectivity["host"] = "owned.example"
        self.assertEqual(self.validate()["reachableAfter"], ["ip4", "ip6"])
        self.assertNotIn("host", self.validate())

    def test_rejects_mismatched_core_revision(self):
        self.lifecycle["coreRevision"] = "c" * 40
        with self.assertRaisesRegex(ValueError, "revision mismatch"):
            self.validate()

    def test_rejects_incomplete_manual_and_connectivity_evidence(self):
        self.manual["checks"]["historyCleared"] = False
        with self.assertRaisesRegex(ValueError, "historyCleared"):
            self.validate()
        self.manual["checks"]["historyCleared"] = True
        self.connectivity["reachableAfter"] = []
        with self.assertRaisesRegex(ValueError, "missing successful HTTPS check"):
            self.validate()
