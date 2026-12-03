# XenoPod X85: LED ring PCB

Two identical boards: one in the lower LED module (base), one in the upper module (lid, mounted flipped).
Everything here comes from [gen_led_ring.py](gen_led_ring.py); change the script, not the outputs, and rerun `python gen_led_ring.py`.

| Top (KiCad 3D render) | Bottom |
|---|---|
| ![top](render_top.png) | ![bottom](render_bottom.png) |

Copper layout (generator preview): ![preview](preview.png)

## Board

| Item | Value |
|---|---|
| Outline | ring, ID 89 mm, OD 103 mm (`ledPcbID` / `ledPcbOD` in the CAD) |
| Stack | 2 layers, 1.6 mm FR-4, 1 oz copper, any mask colour (black hides it best behind the diffuser) |
| LEDs | 24 x WS2812B 5050, centres on r = 47.8 mm, every 15 deg starting at 7.5 deg, tangential |
| Decoupling | 23 x 100 nF 0603, one beside each LED VDD pad (D24 has none: its gap holds the wire pads) |
| Power | 5V on a 0.4 mm top copper ring along the inner edge, GND on a full bottom pour, one GND via per LED and per capacitor |
| Data | D1 to D24 counterclockwise seen from the LED side, starting just after the wire pads |
| Wire pads | 4 through holes, 1.0 mm drill, at 180 deg (over the cable hole of `LEDRingHolder`): 5V, G, DI, DO, labelled on the bottom silkscreen |
| Rules used | 0.2 mm clearance, 0.25 mm signal tracks, 0.5 mm copper to edge, vias 0.6 / 0.3 mm (all within JLCPCB standard rules) |

The generator runs its own clearance check first. When KiCad is installed (`kicad-cli`, KiCad 8 or later) it then fills the GND zone, runs KiCad's DRC and stops on any violation, and plots the Gerbers and drill file with KiCad. Without KiCad it falls back to its built-in Gerber writer.
Last run: KiCad 10.0.8, 0 DRC violations, 0 unconnected pads ([drc_report.txt](drc_report.txt)).

## Files

| File | Use |
|---|---|
| `XenoPod_LED_ring_gerber.zip` | upload to the PCB fab (Gerber X2 + Excellon drill, plotted by KiCad) |
| `gerber/` | the same files, unzipped |
| `bom.csv`, `cpl.csv` | JLCPCB assembly (BOM and placement, coordinates in the Gerber frame: board centre at 60, 60, which is the board's drill / place origin) |
| `XenoPod_LED_ring.kicad_pcb`, `.kicad_pro` | KiCad board (zone filled, saved by KiCad 10) and project with the design rules |
| `drc_report.txt` | KiCad DRC report of the last run |
| `render_top.png`, `render_bottom.png` | KiCad 3D renders |
| `preview.png`, `preview_detail.png` | generator renders of the copper, and of the wire pad area |
| `../../cad/x85/exports/step/LEDRingPCB.step` | 3D model of the populated board (from the Fusion assembly) |

## Before ordering

- **LED pinout**: the footprint follows KiCad's `LED_WS2812B_PLCC4_5.0x5.0mm_P3.2mm` (pad 1 VDD, 2 DOUT, 3 VSS, 4 DIN). Check it against the datasheet of the LEDs you buy; the pin 1 mark on the silkscreen is the short extra line on the inner edge, on the VDD side.
- **LCSC part numbers** in `bom.csv` (WS2812B-B/W C2761795, 100 nF 0603 C14663) are suggestions: check stock and package at order time.
- **Rotations**: in the JLCPCB placement preview, check each LED's pin 1 against the silkscreen tick and fix the rotation offset there if their library footprint uses another zero.
- If you edit the board in KiCad rather than in the generator, rerunning the generator overwrites your edits.

## Wiring

- Feed 5V and GND from the buck converter with 0.5 mm2 (20 AWG) wire. 24 LEDs draw up to 1.45 A at full white; keep a 470 uF capacitor across 5V and GND at the converter.
- Put a 330 ohm resistor in series with DI, close to the controller.
- The lower ring's DO can feed the upper ring's DI (through the electrical conduit) or the accent strips, so one data pin drives everything.
- Wires leave from the bottom side straight into the 5 mm cable hole of the holder floor.

## Fit in the module

The 5050 LEDs (1.6 mm high) leave 0.7 mm under the diffuser top and 0.2 mm to its outer skirt. The light mixing distance is short; if hot spots show through the diffuser, print the diffuser thicker or use a frosted PMMA ring.
