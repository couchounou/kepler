import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from supervisor import tstbthome


class TestDecodeFrame(unittest.TestCase):
    def test_decodes_bthome_advertisement(self):
        frame = bytes.fromhex("0d16D2FC4000010C00000F001100")
        advertisement = SimpleNamespace(
            service_data={tstbthome.BTHOME_ALT_UUID: frame[4:]},
            manufacturer_data={},
        )

        payload = tstbthome.extract_bthome_payload(advertisement)
        assert payload is not None
        self.assertEqual(tstbthome.decode_frame(payload), {
            "packet_id": 1,
            "voltage_v": 0.0,
            "binary_state": False,
            "binary_state_0x11": False,
            "frame_type": "advertising_beacon",
        })

    def test_decodes_nonzero_values(self):
        decoded = tstbthome.decode_frame(bytes.fromhex("00ff0cd2040f011101"))
        self.assertEqual(decoded["packet_id"], 255)
        self.assertEqual(decoded["voltage_v"], 1.234)
        self.assertTrue(decoded["binary_state"])
        self.assertTrue(decoded["binary_state_0x11"])

    def test_binary_states_are_independent(self):
        decoded = tstbthome.decode_frame(bytes.fromhex("0f001101"))
        self.assertFalse(decoded["binary_state"])
        self.assertTrue(decoded["binary_state_0x11"])

    def test_truncated_voltage_is_reported(self):
        with self.assertLogs(level="WARNING"):
            decoded = tstbthome.decode_frame(bytes.fromhex("00010c01"))
        self.assertEqual(decoded["packet_id"], 1)
        self.assertNotIn("voltage_v", decoded)


class TestScan(unittest.IsolatedAsyncioTestCase):
    async def test_scan_with_and_without_state(self):
        device = SimpleNamespace(address="AA:BB:CC:DD:EE:FF")
        advertisement = SimpleNamespace(
            rssi=-50,
            service_data={tstbthome.BTHOME_SERVICE_UUID: b"\x00\x45\xd7\x00\x2e\x37"},
            manufacturer_data={},
        )

        class FakeScanner:
            def __init__(self, detection_callback):
                self.callback = detection_callback

            async def __aenter__(self):
                self.callback(device, advertisement)
                return self

            async def __aexit__(self, exc_type, exc_value, traceback):
                return False

        state_obj = SimpleNamespace(state={})
        with patch.object(tstbthome, "BleakScanner", FakeScanner):
            with self.assertLogs(level="INFO") as logs:
                await tstbthome.scan(duration=0.001)
            self.assertTrue(any("temperature_c" in message for message in logs.output))
            await tstbthome.scan(duration=0.001, state_obj=state_obj)

        self.assertEqual(state_obj.state["bt_temperature"], 21.5)
        self.assertEqual(state_obj.state["bt_humidity"], 55)
        self.assertIn("bt_last_update", state_obj.state)

    async def test_cli_passes_address_as_list(self):
        with patch("sys.argv", ["tstbthome.py", "scan", "--address", "AA:BB:CC:DD:EE:FF"]):
            with patch.object(tstbthome, "scan", new_callable=AsyncMock) as scan:
                await tstbthome.main()
        scan.assert_awaited_once_with(target_address=["AA:BB:CC:DD:EE:FF"], duration=None)


if __name__ == "__main__":
    unittest.main()
