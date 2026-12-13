import unittest
from collections import namedtuple
from types import SimpleNamespace
from unittest.mock import patch

from bleak.backends.device import BLEDevice
from bleak.backends.scanner import AdvertisementData

from supervisor import ble_device_manager


DeviceKey = namedtuple("DeviceKey", ["key"])


class TestBTHomeState(unittest.TestCase):
    def setUp(self):
        with patch.object(ble_device_manager, "SolarCharger"):
            self.manager = ble_device_manager.GlobalStateManager("key")
        self.packet = 0

    def update(self, measurements, binary_measurements):
        def values(data):
            return {DeviceKey(key): SimpleNamespace(native_value=value) for key, value in data.items()}

        annotation = SimpleNamespace(
            title="Shelly",
            entity_values=values(measurements),
            binary_entity_values=values(binary_measurements),
        )
        self.packet += 1
        self.manager.bthome_parsers["AA:BB:CC:DD:EE:FF"] = SimpleNamespace(update=lambda _: annotation)
        with patch.object(ble_device_manager, "BluetoothServiceInfoBleak") as service_info:
            service_info.from_scan.return_value.service_data = {
                "0000fcd2-0000-1000-8000-00805f9b34fb": bytes([self.packet])
            }
            self.manager.update_bthome("AA:BB:CC:DD:EE:FF", object(), object())

    def test_numeric_and_binary_values_are_logged_and_stored(self):
        with self.assertLogs(ble_device_manager.logger, level="INFO") as logs:
            self.update({"voltage": 12.07}, {"generic": False, "opening": True})

        state = self.manager.bthome_states["AA:BB:CC:DD:EE:FF"]
        self.assertEqual(state["voltage_v"], 12.07)
        self.assertIs(state["binary_state_0x0f"], False)
        self.assertIs(state["binary_state_0x11"], True)
        self.assertIn('"generic": false', logs.output[0])
        self.assertIn('"opening": true', logs.output[0])

    def test_binary_only_update_preserves_previous_measurement(self):
        self.update({"voltage": 12.07}, {})
        self.update({}, {"generic": True, "opening": False})

        state = self.manager.bthome_states["AA:BB:CC:DD:EE:FF"]
        self.assertEqual(state["voltage_v"], 12.07)
        self.assertIs(state["binary_state_0x0f"], True)
        self.assertIs(state["binary_state_0x11"], False)

    def test_repeated_and_non_bthome_advertisements_are_not_logged(self):
        address = "AA:BB:CC:DD:EE:FF"
        device = BLEDevice(address, "Shelly", None)
        uuid = "0000fcd2-0000-1000-8000-00805f9b34fb"

        def advertisement(service_data, rssi=-81):
            return AdvertisementData(None, {}, service_data, [], None, rssi, ())

        first = advertisement({uuid: bytes.fromhex("4000010c902e0f001100")})
        duplicate = advertisement({uuid: bytes.fromhex("4000010c902e0f001100")}, -90)
        unrelated = advertisement({})
        new_packet = advertisement({uuid: bytes.fromhex("4000020c902e0f011100")})

        with patch.object(ble_device_manager.logger, "info") as info, patch.object(ble_device_manager, "time") as clock:
            clock.monotonic.side_effect = [100, 101, 102, 132]
            for adv in (first, duplicate, unrelated, new_packet):
                self.manager.update_bthome(address, device, adv)
            self.manager.update_bthome(address, device, new_packet)

        self.assertEqual(info.call_count, 3)
        self.assertEqual(self.manager.bthome_states[address]["voltage_v"], 11.92)
        self.assertTrue(self.manager.bthome_states[address]["binary_state_0x0f"])

    def test_device_parsers_keep_values_separate(self):
        uuid = "0000fcd2-0000-1000-8000-00805f9b34fb"
        first = BLEDevice("AA:BB:CC:DD:EE:01", "First", None)
        second = BLEDevice("AA:BB:CC:DD:EE:02", "Second", None)
        voltage = AdvertisementData(None, {}, {uuid: bytes.fromhex("4000010c902e")}, [], None, -81, ())
        binary = AdvertisementData(None, {}, {uuid: bytes.fromhex("4000010f01")}, [], None, -81, ())

        self.manager.update_bthome(first.address, first, voltage)
        self.manager.update_bthome(second.address, second, binary)

        self.assertEqual(self.manager.bthome_states[first.address]["voltage_v"], 11.92)
        self.assertIsNone(self.manager.bthome_states[second.address]["voltage_v"])
        self.assertTrue(self.manager.bthome_states[second.address]["binary_state_0x0f"])


if __name__ == "__main__":
    unittest.main()
