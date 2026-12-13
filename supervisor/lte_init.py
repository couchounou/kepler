import time
import subprocess
import socket
import logging
import serial
import sys


MODEM_PORT = "/dev/ttyACM0"
BAUDRATE = 115200
APN = "sl2fr"
PING_TARGET = "8.8.8.8"
MAX_WAIT_NETWORK = 120


def send_at(ser, command, delay=0.5, log=False):
    """Envoyer une commande AT et retourner la réponse"""
    ser.write((command + "\r").encode())
    time.sleep(delay)
    resp = ser.read_all().decode(errors="ignore")
    if log or logging.getLogger().isEnabledFor(logging.DEBUG):
        logging.info("%s>%s", command, resp)
    return resp


def wait_network_registration(ser, timeout=MAX_WAIT_NETWORK):
    """Attendre que le modem soit enregistré sur le réseau LTE"""
    logging.info("[LTE] ...try registering...")
    for _ in range(timeout):
        resp = send_at(ser, "AT+CREG?")
        if "+CREG: 0,1" in resp or "+CREG: 0,5" in resp:
            logging.info("[LTE] Modem registered on network")
            return True
        time.sleep(1)
    logging.info("[LTE] ❌ Failed: modem not registered")
    return False


def reset_modem():
    logging.info("[LTE] Resetting modem...")
    try:
        ser = serial.Serial(MODEM_PORT, BAUDRATE, timeout=1)
        send_at(ser, "AT+CFUN=0", 1)
        send_at(ser, "AT+CFUN=1", 1)
        ser.close()
        logging.info("[LTE] Modem reset command sent")
    except Exception as e:
        logging.info("[LTE] Error resetting modem: %s", e)


def is_reg(ser):
    resp = send_at(ser, "AT+CFUN?")
    if "+CFUN: 1" not in resp:
        logging.info("[LTE] ❌ Modem not initialized")
        return False
    resp = send_at(ser, "AT+CREG?")
    if "+CREG: 0,1" in resp or "+CREG: 0,5" in resp:
        logging.info("[LTE] Modem registered")
        return True
    if "+CREG: 0,2" in resp:
        logging.info("[LTE] Modem still waiting for registration")
        time.sleep(3)
        return True
    return False


def test_ping(num: int = 2, target: str = "8.8.8.8", timeout: int = 2) -> bool:
    try:
        if sys.platform == "win32":
            cmd = ["ping", "-n", str(num), "-w", str(timeout * 1000), target]
        else:
            cmd = ["ping", "-W", str(timeout), "-c", str(num), target]

        logging.debug("[LTE] Test ping : %s", cmd)
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            check=False
        )

        if result.returncode == 0:
            logging.info("[LTE] Internet OK")
            return True
        else:
            logging.info(f"[LTE] Internet KO: {result.stderr}".strip())
            return False
    except Exception as e:
        logging.info("[LTE] Error during ping test: %s", e)
        return False


def wlan0_has_internet(timeout=1) -> bool:
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(timeout)
        sock.setsockopt(socket.SOL_SOCKET, 25, b"wlan0\0")
        sock.connect((PING_TARGET, 53))
        sock.close()
        return True
    except OSError:
        return False


def ready_or_connect(force=False) -> tuple[bool, bool, bool, int]:
    is_registered = False
    lte_failed = False
    if wlan0_has_internet():
        logging.info("[LTE] WLAN0 already connected to internet.")
        try:
            is_registered = is_reg(serial.Serial(MODEM_PORT, BAUDRATE, timeout=1))
        except Exception as e:
            logging.info("[LTE] Error opening serial port: %s", e)
        return True, False, is_registered, lte_failed

    if not force and test_ping(target=PING_TARGET):
        logging.info("[LTE] LTE already connected")
        return True, True, True, lte_failed

    logging.info("[LTE] LTE not connected, initializing...")
    try:
        ser = serial.Serial(MODEM_PORT, BAUDRATE, timeout=1)
        time.sleep(1)
    except Exception as e:
        logging.info("[LTE] Error opening serial port: %s", e)
        return False, False, False, lte_failed

    send_at(ser, "AT")
    if not is_reg(ser) or force:
        logging.info("[LTE] Init modem...")
        send_at(ser, "AT+CFUN=1", 1)
        send_at(ser, f'AT+CGDCONT=1,"IP","{APN}"', 1)
        is_registered = True

    if not wait_network_registration(ser):
        ser.close()
        return False, False, False, lte_failed

    resp = send_at(ser, "AT+CGACT=1,1", 1, log=True)
    if "OK" not in resp:
        logging.error("[LTE] ❌ Activation PDP context failed: %s", resp.strip())
        logging.info("[LTE] Diagnostic: AT+CREG? -> %s", send_at(ser, "AT+CREG?"))
        logging.info("[LTE] Diagnostic: AT+CGREG? -> %s", send_at(ser, "AT+CGREG?"))
        logging.info("[LTE] Diagnostic: AT+CGATT? -> %s", send_at(ser, "AT+CGATT?"))
        logging.info("[LTE] Diagnostic: AT+CSQ -> %s", send_at(ser, "AT+CSQ"))
        logging.info("[LTE] Diagnostic: AT+CGDCONT? -> %s", send_at(ser, "AT+CGDCONT?"))
        reset_modem()
        ser.close()
        lte_failed = True
        return False, False, False, lte_failed
    logging.info("[LTE] Activating PDP context: %s", resp)
    ser.close()
    success = test_ping(target=PING_TARGET)
    if not success:
        logging.info("[LTE] ❌ LTE init. seems to have failed after PDP activation")
        lte_failed = True
    logging.info("[LTE] ✅ LTE init. successful" if success else "[LTE] ❌ LTE init. failed")
    return success, success, is_registered, lte_failed


def is_lte_used(dest=PING_TARGET) -> bool | None:
    if sys.platform == "win32":
        logging.warning("[LTE] LTE detection is unavailable on Windows")
        return None

    out = subprocess.check_output(
        ["ip", "route", "get", dest],
        text=True
    )
    return "dev eth0" in out


if __name__ == "__main__":
    logging.info(ready_or_connect(force=False))
