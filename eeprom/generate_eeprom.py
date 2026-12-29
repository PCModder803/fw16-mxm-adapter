#!/usr/bin/env python3
"""Build adapter_eeprom.bin, the module descriptor for U3 (BR24G32, I2C 0x50).

    python generate_eeprom.py [--apu-fan-off 35 --apu-fan-max 55 --min-rpm 1500] [-o adapter_eeprom.bin]
    python generate_eeprom.py --show adapter_eeprom.bin

The layout and the values that matter come from Framework's public sources:
  - FrameworkComputer/ExpansionBayConfigurationGenerator (config_definition.h, PCIE_THERMAL_3RDPARTY);
  - FrameworkComputer/EmbeddedController, branch fwk-lotus-azalea-19573 (lotus/src/gpu_configuration.c,
    thermal.c), which is the code that reads it.
Differences from Framework's third-party template, and why:
  - GPU_PCIE_MUX_SEL stays low: high reroutes DP_A AUX to the second SSD's clock.
  - GPIO2 is the AC/DC output (as on Framework's AMD module): it drives the card's PWR_LEVEL through U2.
  - GPIO0/1 are unused inputs: nothing is connected to them on the adapter.
  - Each fan-temperature entry has its own block: the EC applies only the first entry of a block.
  - The fans always run while the laptop is on, at a higher minimum speed. The published EC sets the bay
    fans from the APU and from Framework's own GPU modules' die sensor only; it reads the adapter's F75303
    but does not use it for fan speed, so the card's heat alone will not speed the fans up. Two settings,
    because the firmware lines differ: newer ones (e.g. fwk-sunflower-dahlia-2026-09-30) have an
    always-on fan flag but reset the APU-board curve after reading the EEPROM; fwk-lotus-azalea-19573
    ignores the flag but keeps the curve, which here starts at 35 C.
    Under load, host software must raise the fan speed (framework_tool --fansetduty).
"""
import argparse, os, struct, zlib

G3, S5, S4, S3, S0 = range(5)
FAN_ALWAYS_ON = 1
IN, OUT_LOW = 1 << 16, (1 << 17) | (1 << 18)
PCIE_8X1, VENDOR_PCIE_ACCESSORY = 0, 4
B_GPIO, B_THERM, B_FAN, B_PCIE, B_SUBSYS, B_VENDOR, B_TEMP = 1, 2, 3, 6, 9, 10, 13
UNUSED, HIGH, ACDC = 0, 1, 3
PINS = {1: "GPIO0", 2: "GPIO1", 3: "GPIO2", 4: "GPIO3", 15: "PCIE_MUX_SEL", 16: "VSYS_EN", 17: "VADP_EN",
        18: "FAN_EN", 19: "3V_5V_EN"}
SENSORS = {0: "ambient", 1: "charger", 2: "APU board", 3: "APU die", 4: "F75303 local", 5: "F75303 D1 (Q1)",
           6: "F75303 D2 (Q2)", 7: "AMD module die"}

def block(kind, body): return struct.pack("<BB", kind, len(body)) + body
def gpio(pin, func, flags, domain): return struct.pack("<BBIB", pin, func, flags, domain)
def fan(idx, lo, hi, flags=0): return block(B_FAN, struct.pack("<BBHHHHH", idx, flags, lo, 0, lo, hi, 0))
def temp(idx, off, full): return block(B_TEMP, struct.pack("<BHH", idx, off + 273, full + 273))
def therm(addr): return block(B_THERM, struct.pack("<BBII", 1, addr, 0, 0))
def serial(s): return s.encode("ascii").ljust(20, b"\0")

def image(sn, blocks):
    head = struct.pack("<4sIHHHH20sII", b"\x32\xac\0\0", 48, 0, 1, 8, 0, serial(sn), len(blocks), zlib.crc32(blocks))
    return head + struct.pack("<I", zlib.crc32(head)) + blocks

def adapter(sn="FW16MXMADAPTER0001", pcb="FW16MXMPCB00000001", apu_off=35, apu_max=55, min_rpm=1500):
    pins = [(1, UNUSED, IN, G3), (2, UNUSED, IN, G3), (3, ACDC, OUT_LOW, S3), (4, UNUSED, IN, G3),
            (15, UNUSED, OUT_LOW, G3), (16, HIGH, OUT_LOW, S3), (17, UNUSED, OUT_LOW, G3),
            (18, HIGH, OUT_LOW, S0), (19, HIGH, OUT_LOW, S5)]
    return image(sn, b"".join([
        block(B_PCIE, bytes([PCIE_8X1])), fan(0, min_rpm, 4700, FAN_ALWAYS_ON), fan(1, min_rpm, 4500, FAN_ALWAYS_ON),
        block(B_VENDOR, bytes([VENDOR_PCIE_ACCESSORY])), block(B_GPIO, b"".join(gpio(*p) for p in pins)),
        therm(0x4D), temp(2, apu_off, apu_max), temp(4, 50, 80), temp(5, 50, 80), temp(6, 50, 80),
        block(B_SUBSYS, b"\x01" + serial(pcb))]))

def show(d):
    """Read an image the way the EC does; raises if the EC would reject it."""
    magic, length, major, minor, hw, rev, sn, blen, bcrc, hcrc = struct.unpack("<4sIHHHH20sIII", d[:48])
    assert magic == b"\x32\xac\0\0" and length == 48 and (major, minor) == (0, 1), "bad header"
    assert zlib.crc32(d[:44]) == hcrc, "header CRC"
    assert len(d) == 48 + blen and zlib.crc32(d[48:]) == bcrc, "descriptor CRC or length"
    print("serial", sn.rstrip(b"\0").decode(), "| %d bytes, CRCs good" % len(d))
    o = 48
    while o < len(d):
        kind, n = d[o], d[o + 1]; b = d[o + 2:o + 2 + n]; o += 2 + n
        assert len(b) == n, "block overruns"
        if kind == B_GPIO:
            for i in range(0, n, 7):
                p, f, fl, dom = struct.unpack("<BBIB", b[i:i + 7])
                print("  pin %-13s function %d  %s  from %s" % (PINS.get(p, p), f, "input" if fl & IN else "output low",
                      ["G3", "S5", "S4", "S3", "S0"][dom]))
        elif kind == B_FAN: print("  fan %d: min %d, start %d, max %d rpm%s" % ((b[0],) + tuple(struct.unpack("<HHHHH", b[2:])[i] for i in (0, 2, 3)) + (", always on" if b[1] & 1 else "",)))
        elif kind == B_TEMP:
            i, lo, hi = struct.unpack("<BHH", b[:5]); print("  fan curve, %s: %d to %d C%s" % (SENSORS[i], lo - 273, hi - 273, "" if n == 5 else "  (EC ignores the rest of this block)"))
        elif kind == B_THERM: print("  F75303 at 0x%02X" % b[1])
        elif kind == B_PCIE: print("  PCIe", {0: "x8", 1: "x4", 2: "2 x x4"}[b[0]])
        elif kind == B_VENDOR: print("  vendor", b[0])
        elif kind == B_SUBSYS: print("  part %d serial %s" % (b[0], b[1:].rstrip(b"\0").decode()))
        else: print("  block type", kind, b.hex())

if __name__ == "__main__":
    a = argparse.ArgumentParser(description="Build or show the adapter's EEPROM descriptor")
    a.add_argument("--show"); a.add_argument("-o", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "adapter_eeprom.bin"))
    a.add_argument("--apu-fan-off", type=int, default=35); a.add_argument("--apu-fan-max", type=int, default=55)
    a.add_argument("--min-rpm", type=int, default=1500)
    v = a.parse_args()
    if v.show: show(open(v.show, "rb").read())
    else:
        d = adapter(apu_off=v.apu_fan_off, apu_max=v.apu_fan_max, min_rpm=v.min_rpm)
        open(v.o, "wb").write(d); print("wrote", v.o); show(d)
