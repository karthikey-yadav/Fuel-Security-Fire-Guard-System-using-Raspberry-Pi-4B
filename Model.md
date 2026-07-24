# Physical Prototype

This document describes the physical build used to demonstrate the Fuel
Secure Fire Guard System. The prototype simulates a fuel container +
dispensing path on the bench, using low-cost materials in place of an
actual fuel tank/pump housing.

## Build overview

- **Body:** A repurposed 20L water bottle (Bisleri/"Tempora" style) stands
  in for the fuel container. Its rigid, transparent construction makes it
  easy to mount components externally and visually demonstrate flow.
- **Dispensing neck:** The flow sensor is fitted directly onto the bottle's
  neck/spout, simulating the nozzle path fuel would pass through during
  dispensing. This is the point where every litre passing through is
  counted.
- **Base:** The bottle sits in an inverted black tray/case, giving the
  assembly a flat, stable footing on the bench and keeping the wiring off
  the desk surface.
- **Cap:** The green cap at the base holds a small amount of coloured
  liquid, used during demos to visually simulate fuel without needing an
  actual flammable liquid on the bench.

## Component placement

| Component | Mounted where | Notes |
|---|---|---|
| Flow sensor | Bottle neck/spout | Inline with the simulated dispensing path |
| Raspberry Pi 4B | Mid-body, front face | Central controller, all wiring converges here |
| 16x2 I2C LCD | Upper body, beside the flow sensor | Faces outward for live readout visibility |
| Power regulation module (orange board) | Side of the bottle | Steps down/regulates supply for the sensor stack |
| Wiring | Routed along the bottle's ridges | Yellow/orange/purple leads run from flow sensor and LCD back to the Pi's GPIO header |

## Why this form factor

The goal of the physical build was to prove the sensing + response concept
cheaply and transparently before investing in a proper enclosure or a
real dispensing rig:

- Transparent body lets you visually confirm liquid movement against the
  live flow rate/volume shown on the LCD and terminal.
- All components are externally mounted and visible, useful for
  demonstrating and explaining the system in interviews/demos without
  opening an enclosure.
- Low-cost, easily rebuildable — the same layout can be reproduced with
  another bottle in minutes if needed for a live demo.

## Next iteration

For a production-style version, this would move to a proper enclosure with
the flow sensor plumbed into an actual nozzle line, the flame sensor and
relay-driven water suppression (see `README.md`) mounted near the
dispensing point, and the Pi/LCD housed separately from any liquid path
for safety.
