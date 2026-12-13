# Présentation du projet

Supervision bluetooth de 2 Batteries, temp  et panneaux PV via pi en LTE

## Diffusion BTHome du Shelly Plus UNI

Copier [shelly_bthome.js](shelly_bthome.js) dans un script du Shelly et le démarrer.
Il annonce toutes les cinq secondes la tension de `voltmeter:100`, les états
de `input:0` et `input:1`, et la température de `temperature:100` si disponible.
Les valeurs indisponibles sont omises et signalées dans le journal.
La méthode `BLE.AdvertiseOnce` nécessite le firmware 2.0.0 ou ultérieur et un
appareil compatible avec la diffusion BLE par script. L'identifiant BTHome
`0x11` est défini comme capteur d'ouverture par les récepteurs standards.