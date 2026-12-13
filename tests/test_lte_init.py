import unittest
from unittest.mock import patch

from supervisor import lte_init


class TestPing(unittest.TestCase):
    @patch("supervisor.lte_init.subprocess.run")
    @patch("supervisor.lte_init.sys.platform", "win32")
    def test_uses_windows_ping_options_and_converts_timeout_to_milliseconds(self, run):
        run.return_value.returncode = 0

        self.assertTrue(lte_init.test_ping(num=3, target="example.com", timeout=4))
        run.assert_called_once_with(
            ["ping", "-n", "3", "-w", "4000", "example.com"],
            capture_output=True,
            text=True,
            check=False,
        )

    @patch("supervisor.lte_init.subprocess.run")
    @patch("supervisor.lte_init.sys.platform", "linux")
    def test_keeps_linux_ping_options(self, run):
        run.return_value.returncode = 0

        self.assertTrue(lte_init.test_ping(num=3, target="example.com", timeout=4))
        run.assert_called_once_with(
            ["ping", "-W", "4", "-c", "3", "example.com"],
            capture_output=True,
            text=True,
            check=False,
        )


class TestIsLteUsed(unittest.TestCase):
    @patch("supervisor.lte_init.subprocess.check_output")
    @patch("supervisor.lte_init.sys.platform", "win32")
    def test_windows_reports_unknown_without_running_linux_command(self, check_output):
        with self.assertLogs(level="WARNING"):
            self.assertIsNone(lte_init.is_lte_used())
        check_output.assert_not_called()

    @patch("supervisor.lte_init.subprocess.check_output")
    @patch("supervisor.lte_init.sys.platform", "linux")
    def test_linux_checks_route_interface(self, check_output):
        for route, expected in (("8.8.8.8 dev eth0", True), ("8.8.8.8 dev wlan0", False)):
            with self.subTest(route=route):
                check_output.return_value = route
                self.assertIs(lte_init.is_lte_used("8.8.8.8"), expected)
        check_output.assert_called_with(["ip", "route", "get", "8.8.8.8"], text=True)


if __name__ == "__main__":
    unittest.main()
