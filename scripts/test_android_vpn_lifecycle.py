import unittest

from check_android_vpn_lifecycle import own_vpn, parse_connectivity, switched_network, vpn_residue


WIFI = "NetworkAgentInfo{network{100} lp{{InterfaceName: wlan0}} nc{[Transports: WIFI]}}"
CELLULAR = "NetworkAgentInfo{network{101} lp{{InterfaceName: rmnet0}} nc{[Transports: CELLULAR]}}"
VPN = "NetworkAgentInfo{network{110} lp{{InterfaceName: tun0}} nc{[Transports: WIFI|VPN OwnerUid: 10345]}}"


def network_dump(default, *networks):
    records = "\n".join(f"  {network}\n    Requests: 0" for network in networks)
    return f"Active default network: {default}\n\nCurrent Networks:\n{records}\n\nOther state:\n  {VPN}"


class AndroidVpnLifecycleTest(unittest.TestCase):
    def test_handoff_uses_the_physical_default_and_exact_vpn_owner(self):
        before, initial = parse_connectivity(network_dump(100, WIFI, VPN))
        after, current = parse_connectivity(network_dump(101, CELLULAR, VPN))
        self.assertEqual(own_vpn(initial, 10345).interface, "tun0")
        self.assertEqual(own_vpn(current, 10345).interface, "tun0")
        self.assertIsNone(own_vpn(current, 10346))
        self.assertTrue(switched_network(before, after))
        self.assertFalse(switched_network(before, before))
        vpn_default, _ = parse_connectivity(network_dump(110, WIFI, VPN))
        self.assertFalse(switched_network(before, vpn_default))

    def test_cleanup_ignores_historical_network_records(self):
        _, current = parse_connectivity(network_dump(101, CELLULAR))
        self.assertIsNone(own_vpn(current, 10345))
        links = "1: lo: <UP>\n2: rmnet0@if5: <UP>\n"
        old_interfaces = {"tun0", "tun1"}
        self.assertEqual(vpn_residue(old_interfaces, links, "default dev rmnet0"), set())
        self.assertEqual(vpn_residue(old_interfaces, links, "default dev tun1 table 110"), {"tun1"})
        self.assertEqual(vpn_residue(old_interfaces, links + "3: tun0: <DOWN>\n", ""), {"tun0"})

    def test_missing_fields_fail_closed(self):
        with self.assertRaises(ValueError):
            parse_connectivity("Permission Denial")
        with self.assertRaises(ValueError):
            vpn_residue({"tun0"}, "", "")
        _, networks = parse_connectivity(network_dump(100, WIFI, VPN.replace(" OwnerUid: 10345", "")))
        with self.assertRaises(ValueError):
            own_vpn(networks, 10345)


if __name__ == "__main__":
    unittest.main()
