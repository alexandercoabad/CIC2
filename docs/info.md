<!---
This file is used to generate your project datasheet.
-->

## How it works

A 2nd-order cascaded integrator-comb (CIC) decimator for the 1-bit output of a first-order switched-capacitor delta-sigma modulator
(the digital half of an open-source Sky130 delta-sigma ADC; the analog modulator is a separate design and is not in this tile).

- Input: one bit per clock on `ui[0]` (1 = high).
- Two integrators run at the clock rate, two combs at clock/128 (decimation ratio R = 128, 15-bit modular two's-complement words).
- Output: a 10-bit code (`CODE[9:0]` = the 15-bit CIC word divided by 16, saturated at 1023) on `uo[7:0]` and `uio[1:0]`, updated every 128 clocks. `uio[2]` (`CODE_VALID`) pulses for one clock when the code has just been updated.
- With the intended 1.024 MHz clock the output rate is 8 kS/s (4 kHz signal band). The design is synchronous, so it also works at any lower clock.

An all-ones input gives code 1023, all-zeros gives 0, and an alternating 0101... stream gives about 512. The Verilog is bit-exact against the Python model in `test/cic_model.py`.
The first two output codes after reset are the filter filling up and should be ignored.

## How to test

1. Hold `rst_n` low for a few clocks, then release it.
2. Drive a bitstream into `ui[0]`, one bit per clock edge, for example the 1-bit comparator output of a delta-sigma modulator, or a pattern from a microcontroller (a first-order sigma-delta of a constant gives a DC code).
3. Read `CODE[9:0]` when `CODE_VALID` pulses (or at any time: the code holds its value between updates).

The cocotb tests in `test/` check the pin mapping, compare every output code with the model for a sine delta-sigma bitstream, and check the DC levels.

## External hardware

None for the decimator alone. For a full ADC it needs a delta-sigma modulator driving `ui[0]` from a comparator output. The tile's pins use the IO supply of the board (3.3 V on the Tiny Tapeout demo board; the specification lists 1.71-5.5 V, inputs are not 5 V tolerant), so a 3.3 V comparator output can drive `ui[0]` directly; check the voltage levels of your own board.

## Clock generator (added)

`src/clkgen_sc.v` is the standard-cell two-phase clock generator of the 1.8 V delta-sigma modulator, built from hard `sky130_fd_sc_hd` instances (86 cells: a cross-coupled NOR core, four `dlygate4sd3_1` chains (8, 8, 8 and 48 cells, 72 delay cells), `inv_4 -> inv_16 -> inv_16` phase drivers). It is generated from `layout/clkgen_sc/clkgen_sc.py` of the modulator repository by `gen_verilog.py`; do not edit it by hand.
Its clock input is `ui_in[1]`, not `clk`: wire it to the same clock as `clk`. With the generator on `clk`, clock-tree synthesis built clock trees through the generator's cells and failed (GDS run of 21 Dec). `CLOCK_PERIOD` is 250 ns in `src/config.json` because the generator is timed as a combinational input-to-output path. It adds seven outputs, with these pins: `uio_out[2]` p1a, `uio_out[3]` p1ab, `uio_out[4]` p1, `uio_out[5]` p1b, `uio_out[6]` p2, `uio_out[7]` p2b, `uio_oe[7]` cc. `code_valid` is no longer an output. These pins are wired inside the tile, not to pads.
The RTL simulation (`make -C test`) uses `test/clkgen_sc_sim.v`, a behavioural model with the same ports; the gate-level test uses the real cells from the hardened netlist.
After the GDS action, check that the netlist still holds all 86 clock-generator cells (in particular the 72 delay cells, which are buffers that timing repair may remove or resize) and that no extra buffers sit on the phase nets, then extract the edge timing again.
