from pathlib import Path
import plistlib
from tempfile import TemporaryDirectory
import unittest

from check_macos_vpn_lifecycle import BUNDLE_ID, added_vpn_interface, build_revisions, tunnel_interfaces, tunnel_routes


IPV4 = """Routing tables

Internet:
Destination        Gateway            Flags        Netif Expire
default            192.0.2.1          UGScg          en0
198.51.100/24      link#16            UCS           utun5
"""
IPV6 = """Routing tables

Internet6:
Destination                             Gateway                         Flags         Netif Expire
default                                 fe80::1%en0                     UGcg            en0
2001:db8::/32                           fe80::2%utun5                   UGc           utun5
fe80::%utun1/64                         link#11                         UCI           utun1
"""


class MacOSVpnLifecycleTest(unittest.TestCase):
    def test_build_revisions_must_match_between_app_and_extension(self):
        with TemporaryDirectory() as work:
            app = Path(work) / "VetrOFF.app"
            extension = app / "Contents/PlugIns/PacketTunnel.appex"
            pair = ("a" * 40, "b" * 40)
            for bundle, identifier in ((app, BUNDLE_ID), (extension, BUNDLE_ID + ".PacketTunnel")):
                plist = bundle / "Contents/Info.plist"
                plist.parent.mkdir(parents=True, exist_ok=True)
                plist.write_bytes(plistlib.dumps({
                    "CFBundleIdentifier": identifier, "VetrOFFAppRevision": pair[0], "VetrOFFCoreRevision": pair[1],
                }))
            self.assertEqual(build_revisions(app), pair)
            info = plistlib.loads(plist.read_bytes())
            info["VetrOFFCoreRevision"] = "c" * 40
            plist.write_bytes(plistlib.dumps(info))
            with self.assertRaises(ValueError):
                build_revisions(app)

    def test_exact_interface_and_route_column(self):
        self.assertEqual(tunnel_interfaces("lo0 en0 utun1 utun5 bridge0"), {"utun1", "utun5"})
        self.assertEqual(tunnel_routes(IPV4), {"utun5"})
        self.assertEqual(tunnel_routes(IPV6), {"utun1", "utun5"})
        self.assertEqual(tunnel_routes(IPV6.replace("UGc           utun5", "UGc             en0")), {"utun1"})

    def test_only_one_added_interface_with_a_route_is_accepted(self):
        self.assertEqual(added_vpn_interface({"utun1"}, {"utun1", "utun5"}, {"utun5"}), "utun5")
        self.assertIsNone(added_vpn_interface({"utun1"}, {"utun1", "utun5"}, {"utun1"}))
        with self.assertRaises(ValueError):
            added_vpn_interface({"utun1"}, {"utun1", "utun5", "utun6"}, {"utun5"})

    def test_missing_header_does_not_count_as_cleanup(self):
        with self.assertRaises(ValueError):
            tunnel_routes("Unexpected output")
