// Shelly Plus UNI: BTHome v2 advertisement, firmware 2.0.0 or later.
let INTERVAL_MS = 5000;
let pid = 0;

function hex2(n) {
  let h = (n & 0xFF).toString(16);
  return h.length < 2 ? "0" + h : h;
}

function u16(n) {
  return hex2(n) + hex2(n >> 8);
}

function send() {
  let vm = Shelly.getComponentStatus("voltmeter:100");
  let in0 = Shelly.getComponentStatus("input:0");
  let in1 = Shelly.getComponentStatus("input:1");
  let t0 = Shelly.getComponentStatus("temperature:100");

  pid = (pid + 1) % 256;
  let data = "40" + "00" + hex2(pid);

  if (t0 && typeof t0.tC === "number" && t0.tC >= -327.68 && t0.tC <= 327.67) {
    let temperature = Math.round(t0.tC * 100);
    if (temperature < 0) temperature += 65536;
    data += "02" + u16(temperature);
  } else if (t0) {
    print("Temperature indisponible ou hors plage");
  }

  if (vm && typeof vm.voltage === "number" && vm.voltage >= 0 && vm.voltage <= 65.535) {
    data += "0C" + u16(Math.round(vm.voltage * 1000));
  } else {
    print("Tension indisponible ou hors plage: verifier voltmeter:100");
  }

  if (in0 && typeof in0.state === "boolean") {
    data += "0F" + (in0.state ? "01" : "00");
  } else {
    print("Etat input:0 indisponible");
  }

  if (in1 && typeof in1.state === "boolean") {
    data += "11" + (in1.state ? "01" : "00");
  } else {
    print("Etat input:1 indisponible");
  }

  let adv = hex2(3 + data.length / 2) + "16D2FC" + data;
  print("Trame BTHome:", adv);
  Shelly.call("BLE.AdvertiseOnce", { adv_data: adv }, function (result, error_code, error_message) {
    if (error_code !== 0) print("Erreur BLE:", error_code, error_message);
  });
}

Timer.set(INTERVAL_MS, true, send);
send();
