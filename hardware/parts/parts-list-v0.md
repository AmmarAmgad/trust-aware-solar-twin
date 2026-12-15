# Parts list v0 (P0.8)

What the simulated circuit uses, so the firmware, the Wokwi diagram and this list describe the same node. Not a
shopping list yet: P4.8 chooses the battery, charge controller and load, P5.8 confirms every part against simulated
numbers and prices it, and nothing is powered before the safety review (P6.1, `docs/safety.md`). Rules:
[`.github/instructions/hardware.instructions.md`](../../.github/instructions/hardware.instructions.md), "Parts and
wiring".

Numbers come from [`docs/design/physics.md`](../../docs/design/physics.md) §4 and §11 (placeholders there are
placeholders here) and from the simulated runs in `tasks/P0.8-PLAN.md`. Prices are left empty on purpose: none has
been sourced yet.

## One site = two nodes

| # | Part | Per site | Main node | Reference node | Why (number) |
|---|---|---|---|---|---|
| 1 | ESP32-S3 dev board, ESP32-S3-DevKitC-1 with 8 MB flash (Wokwi part `board-esp32-s3-devkitc-1`) | 2 | 1 | 1 | Firmware 944 kB = 72 % of the default 1.3 MB app partition; 8 MB flash leaves room for a bigger partition. One board per panel: separate keys and identities (hard rule 3) |
| 2 | INA226 current/voltage sensor, I²C address 0x40 | 2 | 1 | 1 | 16-bit shunt ADC, 2.5 µV LSB, bus 0–36 V (decision 0004); Voc at 5 °C ≈ 23.3 V < 36 V |
| 3 | Shunt resistor, 1 %, ≥ 1 W | 2 | **0.01 Ω** | **0.1 Ω** | Full scale 81.92 mV / R = 8.19 A (main) and 0.819 A (reference), above 1.25 × Isc_stc = 7.38 A and 0.78 A. Shunt power at Isc_stc 0.35 W and 0.04 W |
| 4 | DS18B20 temperature sensor, waterproof probe, on the panel back | 2 | 1 | 1 | ±0.5 °C, 12-bit (0.0625 °C), 750 ms conversion; physics §11.2 |
| 5 | Resistor 4.7 kΩ (1-Wire pull-up, DQ to 3.3 V) | 2 | 1 | 1 | In the Wokwi diagram; the 1-Wire bus needs it |
| 6 | Solar panel | 2 | 100 W (Isc_stc 5.90 A, Voc 22.0 V) | 10 W (Isc_stc 0.62 A), run short-circuited through its shunt (physics D1) | Physics §4: placeholders until real datasheets |
| 7 | USB-C cable and 5 V supply for each board | 2 | 1 | 1 | The dev board's own regulator gives 3.3 V to the sensors |

Plus one spare ESP32-S3 board for the project: P6.4 tries provisioning on a spare first.

## Wiring (both nodes)

| From | To | Firmware (`node_config.h`) |
|---|---|---|
| INA226 SDA | ESP32-S3 GPIO 8 | `TT_I2C_SDA` |
| INA226 SCL | ESP32-S3 GPIO 9 | `TT_I2C_SCL` |
| INA226 VCC, GND | 3V3, GND | |
| DS18B20 DQ | ESP32-S3 GPIO 4, and 4.7 kΩ to 3V3 | `TT_ONEWIRE_PIN` |
| DS18B20 VCC, GND | 3V3, GND | |
| Panel current | through the shunt, measured by the INA226 (VIN+ / VIN−) | |
| INA226 VBUS | the shunt's panel side (VIN+), so the bus voltage is the panel's voltage (main) or I × R_shunt (reference, physics §8.4) | |
| Panel negative | the board's GND: the INA226 measures the bus voltage against its own GND, so the panel circuit and the board share one ground | |

The last two rows are not in the Wokwi diagram (its INA226 chip takes voltage and current from sliders), and many
INA226 modules tie VBUS to VIN− on the board: check the module bought. Both are for P5.8 to confirm and for the
safety review (P6.1) before anything is powered.

`hardware/wokwi/diagram.json` is this wiring; `tests/test_wokwi_project.py` checks it uses the firmware's pins.

## Notes for P5.8

- **Shunts (physics Q3, decided in P0.8: keep).** With 0.01 Ω and 0.1 Ω both channels clip briefly above about
  1300 W/m² (edge-of-cloud enhancement, Isc ≈ 8.4 A and 0.89 A); the simulator models the clip. A 0.08 Ω reference
  shunt (full scale 1.02 A) would remove it there but changes physics §6.5 and the worked example; not done.
- Many INA226 breakout modules carry a 0.1 Ω shunt (marked R100): right for the reference node. The main node needs
  0.01 Ω (R010) rated for the current, on the module or external. Check the marking on the parts bought.
- The INA226 settings the firmware writes: config 0x4527 (16-sample averaging, 1.1 ms conversions, continuous),
  calibration 2048 for both nodes, current LSB 0.25 mA (main) and 0.025 mA (reference).
- Not in v0: battery, charge controller, load, fuses and enclosure (P4.8, P5.8; physics §4's sizing rule applies to
  the fuse), and the **load relay** the main node switches on the gateway's command (decision 0012: the part, its
  safe state and the firmware switching are P4.8's, the part on this list P5.8's).
