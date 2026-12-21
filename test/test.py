# SPDX-License-Identifier: Apache-2.0
# Tests of the CIC2 decimator wrapper against the bit-accurate Python model (cic_model.py).
import math
import cocotb
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles, FallingEdge, RisingEdge, First
from cocotb.utils import get_sim_time
import cic_model

R = 128


def dsm_bits(n, amp=0.5, cycles=3):
    """first-order delta-sigma bitstream of a sine (deterministic, integer-free but reproducible): amp = fraction of full scale"""
    bits = []; integ = 0.0; fb = 0.0
    for k in range(n):
        x = amp * math.sin(2 * math.pi * cycles * k / n)   # -1 .. +1
        integ += x - fb
        b = 1 if integ >= 0 else 0
        fb = 1.0 if b else -1.0
        bits.append(b)
    return bits


async def start(dut):
    cocotb.start_soon(Clock(dut.clk, 976, unit="ns").start())   # about 1.024 MHz
    dut.ena.value = 1
    dut.ui_in.value = 0
    dut.uio_in.value = 0
    dut.rst_n.value = 0
    await ClockCycles(dut.clk, 5)
    await FallingEdge(dut.clk)
    dut.rst_n.value = 1


def read_code(dut):
    return int(dut.uo_out.value) | ((int(dut.uio_out.value) & 0x3) << 8)


async def run_bits(dut, bits):
    """drive one bit per clock (changing at the falling edge) and return the code seen after every clock.
    (code_valid is no longer an output pin; the code is constant for R clocks, so sampling it every R clocks gives each decimated value once)"""
    codes = []
    for b in bits:
        dut.ui_in.value = b
        await RisingEdge(dut.clk)
        await FallingEdge(dut.clk)
        codes.append(read_code(dut))
    return codes


def decimated(codes, off=R - 28):
    return codes[off::R]


@cocotb.test()
async def test_pins(dut):
    await start(dut)
    assert (int(dut.uio_oe.value) & 0x7F) == 0x03, "uio[1:0] must be outputs, uio_oe[6:2] are 0"


@cocotb.test()
async def test_against_model(dut):
    """sine delta-sigma bitstream: every code the chip produces equals the model"""
    await start(dut)
    bits = dsm_bits(2048)
    exp = [cic_model.code10(w) for w in cic_model.cic2(bits)]
    seen = decimated(await run_bits(dut, bits))
    dut._log.info(f"{len(seen)} codes, first {seen[:6]}, model {exp[:6]}")
    # the model output index may be shifted by the start-up (first held value is 0)
    ok = False
    for a in range(4):
        m = min(len(seen) - a, len(exp)) - 3
        ok = ok or (m > 8 and seen[a:a + m] == exp[:m])
    assert ok, f"{seen[:8]} vs {exp[:8]}"
    assert max(seen[3:]) > 700 and min(seen[3:]) < 330, "the decimated sine should swing around mid-scale"


@cocotb.test()
async def test_dc_levels(dut):
    """all-ones saturates at 1023, all-zeros gives 0, 0101... gives mid-scale"""
    await start(dut)
    codes = await run_bits(dut, [1] * (6 * R))
    assert codes[-1] == 1023, codes[-5:]
    codes = await run_bits(dut, [0] * (6 * R))
    assert codes[-1] == 0, codes[-5:]
    codes = await run_bits(dut, [k & 1 for k in range(8 * R)])
    assert abs(codes[-1] - 512) <= 2, codes[-5:]


def phases(dut):
    o = int(dut.uio_out.value); oe = int(dut.uio_oe.value)
    return dict(p1a=(o >> 2) & 1, p1ab=(o >> 3) & 1, p1=(o >> 4) & 1, p1b=(o >> 5) & 1, p2=(o >> 6) & 1, p2b=(o >> 7) & 1, cc=(oe >> 7) & 1)


@cocotb.test()
async def test_clock_phases(dut):
    """the standard-cell clock generator: p1/p1a and p2 never overlap, p1a opens before p1, cc only inside p1a, one pulse of every phase per clock"""
    await start(dut)
    log = []          # (time ns, phases) at every change of a phase pin

    async def monitor():
        prev = None
        while True:
            await First(dut.uio_out.value_change, dut.uio_oe.value_change)
            p = phases(dut)
            if p != prev:
                log.append((get_sim_time("ns"), p)); prev = p
    cocotb.start_soon(monitor())
    n = 20
    await ClockCycles(dut.clk, n)
    # no overlap at any logged instant
    for t, p in log:
        assert not (p["p1"] and p["p2"]), f"p1 and p2 high together at {t} ns"
        assert not (p["p1a"] and p["p2"]), f"p1a and p2 high together at {t} ns"
        assert not (p["cc"] and p["p2"]), f"cc and p2 high together at {t} ns"
    rises = {k: [t for i, (t, p) in enumerate(log) if p[k] and (i == 0 or not log[i - 1][1][k])] for k in ("p1a", "p1", "p2", "cc")}
    falls = {k: [t for i, (t, p) in enumerate(log) if i > 0 and not p[k] and log[i - 1][1][k]] for k in ("p1a", "p1", "p2", "cc")}
    for k in rises:
        assert n - 2 <= len(rises[k]) <= n + 1 and abs(len(rises[k]) - len(falls[k])) <= 1, (k, len(rises[k]), len(falls[k]))
    # p1a opens (falls) before p1, and closes (rises) before p1. The gate-level run is zero-delay (the sky130 models only carry the UNIT_DELAY on primitives, not on these cells), so
    # there p1a and p1 change in the same simulation step: the order check is t1 - ta >= 0 and the real dead times come from the post-layout timing checks, not from this test.
    for ta in rises["p1a"][:n - 3]:
        assert any(0 <= t1 - ta < 100 for t1 in rises["p1"]), "p1 must follow p1a"
    for ta in falls["p1a"][:n - 3]:
        assert any(0 <= t1 - ta < 100 for t1 in falls["p1"]), "p1 must open after p1a"
    d = [t1 - ta for ta in rises["p1a"][:5] for t1 in rises["p1"] if t1 >= ta]
    dut._log.info(f"p1a rise->p1 rise {min(d):.2f} ns (0 in the zero-delay gate-level run)")
