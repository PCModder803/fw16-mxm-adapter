# FW16 Expansion Bay -> MXM adapter : schematic v6 (full mock-up, with placeholders)

Open `fw16_mxm_adapter.kicad_pro` in KiCad (built and checked with KiCad 10). The project
footprint library `fw16_mxm.pretty` is registered through `fp-lib-table`.
`fw16_mxm_adapter_schematic.pdf` shows the same schematic (one A0 sheet) with no KiCad needed.
`fw16_mxm_adapter_bom_draft.csv` lists every part with its footprint and notes; "TBD" marks an unresolved choice.

Target: Graphics Module bay, MXM 3.0 Type B card (X-Vision RX 6600 XT): 100 W total board power
(105 W TDP), 82 x 105 mm, 0-55 C operating, supplied bare with no cooler. At 100 W it draws 5.0 A from
VSYS at 20 V (AC) or 6.6 A at 15.2 V (battery), within the eFuse's 9.9 A limit and the host's 10.5 A.

Third-party documents (Framework's PDFs and drawings, datasheets, and the crops in `reference/evidence/`)
are kept locally but not published in this repository; the tables below name each source.
The community board this started from is on the Framework forum (t/74018).

## What is in the schematic
| Block | Parts | Source |
|---|---|---|
| Signal interposer | J1, 74 pins | FrameworkComputer/ExpansionBay Electrical/README.md |
| Power interposer | J2, 74 pins | same |
| MXM 3.0 socket | J3, 278 pins (Foxconn AS0B826-S55B-7H) | MXM 3.1 r1.0 Table 3.2/3.3 (all 278 pins checked); ADLINK MXM-AXe + Advantech SKY-MXM-RTX3000 manuals |
| MXM system-board parts | U6 SN74LV1T08 (card PWR_EN = 1.8 V host PWR_EN AND eFuse PG, at 3.3 V; R19 100k pull-down, R40 150k PG pull-up, C48); R36 PEX_STD_SW# 7.15k pull-down; R37 PWR_GOOD and R38 TH_ALERT# 10k pull-ups | MXM 3.1 sec 3.4.1, Tables 3.6, 3.11, 3.30 |
| PCIe x8 | R20-R35 0R (host->card), C10-C25 220 nF (card->host) | community board + a-little-wifi frmw-16-MXM-E-port |
| DisplayPort A (internal panel) | C26-C35 100 nF DC blocking; HPD direct, R14 DNP | Advantech manual: DC blocking + HPD conditioning on the system board |
| Card power | D1 SMBJ20A; U1 TPS25982 eFuse: ILIM 147R = 9.9 A, UVLO 6.5 V (442k/100k), IMON 1.33k, dVdT 4.7 nF (~1 V/ms), retry 2.2 nF (~100 ms, 4 retries then latch-off); C1/C4 KEMET T521X476M035ATE070 (47 uF 35 V polymer tantalum, 4.0 mm tall) | TI datasheet SLVSEI3D equations; SMBJ20A / T521X476M035ATE070 distributor data |
| 5 V / 3.3 V | host 5V_ALW (2.5 A) / 3V3_ALW (2.0 A), C2/C3 bulk | ExpansionBay README |
| Power control | host PWR_EN (1.8 V APU GPIO) -> U6 -> MXM PWR_EN; MXM PWR_GOOD -> host PWR_GOOD and pin 53 | MXM 3.1 sec 3.4.1; 1.8 V level from Framework forum t/74018 post 233; U6 per TI SCLS739F |
| PEX_RST# source | R41 0R (fitted): host PEX_RST#. R42 0R DNP: power pin 52 (EC's EXT_SSD1_RST# in SSD-mode descriptors). Fit one only | Fallback for the BIOS dropping PEX_RST# with x8 descriptors (forum t/74018 posts 201-203) |
| Thermal / panel | TH_ALERT#, PNL_* straight J1 <-> J3; TH_OVERT# J3 -> J1 through D2 (BAT54WS) | community board, a-little-wifi |
| Overheat shutdown | U7 SN74LVC1G74 latch + Q3 BSS138 pull the eFuse's EN low when the card asserts TH_OVERT#; R43/R44/C49 pull-up and filter, R45/R46/C50 VSYS sense, R47, C51 | TI SCES794G, SLVSEI3D; MXM 3.1 (power off within 500 ms) |
| Module EEPROM | U3 BR24G32 (32 Kbit) at 0x50 on I2C_*_ALW | FW EC gpu_configuration.c reads 0x50 with 16-bit offsets |
| Module ID | R1/R2 330k on ID0/ID1 -> BOARD_VERSION_12 on both = "dual interposer device" | FW EC gpu.c + adc.c thresholds; forum t/74018 original poster: 330k always passed detection |
| Power pins 52/53 | R13 0R: PWR_GOOD -> pin 53 (FBVDD_PWRGD in GPU mode); pin 52 (GC6_FB_EN3V3) NC; MXM SMB_CLK/DAT NC | FW16 7040 mainboard interface schematic p.3 (UC77 / UC78) |
| Test pads | TP1-TP4: 3V3, SDA, SCL, GND for programming U3 on the board; TP5: power pin 53 (FBVDD_PWRGD) | - |
| Fans (graphics bay) | J4/J5 Hefeng AFC58-S04FIA-R1: 1 +12V, 2 SPEED, 3 PWM, 4 GND | FW_EXPANSION_BAY_PCB sheet 2 pin table; Hefeng AFC58 drawing; Cooler Master UMA fan spec (FPC 1 = -, 4 = +, mirrored) |
| Fan-control sensor | U4 F75303M (MSOP-10) @0x4D on I2C_*_ALW, remote diodes Q1/Q2 (MMBT3906) on the card's VRM / VRAM, C46/C47 2.2 nF across D+/D- | Framework PCIE_THERMAL_3RDPARTY descriptor; pinout, filter caps and address 0x4D (8-bit 0x9A) from the FW16 mainboard's own F75303M (7040 interface schematic p.9) |

## Footprints
- Stock KiCad footprints for passives, D1 (D_SMB), U3 (TSSOP-8) and U4 (MSOP-10_3x3mm_P0.5mm).
- U4 F75303M pinout: 1 VCC, 2 DP1, 3 DN1, 4 DP2, 5 DN2, 6 GND, 7 THERM#, 8 ALERT#, 9 SDA, 10 SCL, read
  from the FW16 mainboard's own sensor UTH1 (7040 interface schematic p.9).
- `TI_RGE0024M_VQFN-24_4x4mm_P0.5mm_2EP` (U1): TI example board layout 4223975/B. Pads 0.575 x 0.24 at
  0.5 mm, rows at 3.825 mm; pad 25 (IN) 2.7 x 1.45 at y -0.625, pad 26 (GND) 2.7 x 0.85 at y +0.925.
  Paste on both is split into windows per TI's stencil example (0.125 mm stencil).
- `Hefeng_AFC58-S04F_1x04_P0.5mm_Horizontal` (J4/J5): Hefeng drawing. Pads 0.30 x 1.10 at 0.5 mm; nail pads
  1.0 x 2.0, inner edge 1.60 from pin 1, top edge 1.60 below the signal pads.
- Crops of the source drawings for both, and for the fan pinout, are kept locally in `reference/evidence/`
  (not published here).
- The interposer and MXM footprints in `fw16_mxm.pretty` were built from the community board in `reference/`:
  - `FW16_FXBeam_Signal` / `FW16_FXBeam_Power`: the community interposer footprint split in two, with pads
    renumbered by position to the Framework README pin numbers. This also removes the duplicate PJ1/PJ2/PJ3
    pad bug. Both footprints keep the original origin, so **J1 and J2 must be placed at the same XY**.
    All 148 pads match Framework's FW_EXPANSION_BAY_PCB drawing (within 0.01 mm); that drawing asks for
    gold contact pads (order ENIG). The contacts get no solder paste.
  - `MXM3_AS0B826-S55B-7H`: the merged power pads are split so every MXM pin has a pad.
    S55B is chosen: 5.5 mm overall with a 2.7 mm gap under the card (Critical Link wiki; Foxconn's sheet
    gives only the overall height). The adapter PCB is 1.2 mm, matching Framework's reference board and its
    M2 inserts. Checked against Foxconn's AS-series datasheet: all pad positions match; pegs set to its
    1.10 / 1.60 mm; courtyard added.
  - The 2.7 mm interposer screw holes are 16.65 mm apart, matching Framework's FW_EXPANSION_BAY_PCB_0807
    drawing (`reference/framework_pcb_ref/`). Each has a 4.8 mm
    solder ring on the underside for the ES00000NY00 insert (4.0 mm flange).
- Every symbol pin has a matching footprint pad (checked from the netlist); all 100 parts have footprints. The five test pads are bare copper and
  not in the BOM.

## How the FW16 EC handles the bay (from FrameworkComputer/EmbeddedController, lotus sources)
- The EC reads ID0/ID1 on its ADC. BOARD_VERSION_12 on both is "dual interposer device". The bay only
  powers up while the F_BEAM hatch switch is closed.
- It then turns on the module's 3V/5V and waits 150 ms. Next it reads the EEPROM at 0x50 (fallback 0x52)
  with 16-bit offsets on I2C_PORT_GPU0, the ALW bus.
- **VSYS and the fans are enabled only by the EEPROM descriptor.** A blank EEPROM makes the EC fall back
  to dual-SSD mode (PCIe x4x2) with no GPU power.
- The descriptor is `eeprom/adapter_eeprom.bin`, built by `eeprom/generate_eeprom.py` (see "EEPROM" below).
  It follows ExpansionBayConfigurationGenerator's `PCIE_THERMAL_3RDPARTY`: PCIE_8X1, VSYS_EN, FAN_EN,
  3V_5V_EN and an F75303 at 0x4D. Main changes:
  - `GPU_PCIE_MUX_SEL` to LOW: the template sets it HIGH, which reroutes DP_A AUX to the SSD2 PCIe clock.
  - `gpio2` (GPU_2A2_GPIO2_EC) to `GPIO_FUNC_ACDC`, `GPIO_OUTPUT_LOW`, `POWER_S3`, as in Framework's r23m
    descriptor. The EC then drives it with `extpower_is_present()` (high on any external power), which
    sets the card's PWR_LEVEL through U2. Left as the template's input, the card stays at reduced power.
- **The card's heat does not control the fans.** The EC reads the F75303 but sets the bay fans only from
  the APU and from Framework's own GPU modules' die sensor (`thermal.c`, both the 7040 branch and
  fwk-sunflower-dahlia-2026-09-30). The descriptor therefore keeps the fans running at 1500 rpm or more;
  under load, software on the laptop must raise them (`framework_tool --fansetduty`).
- **Nothing in the published EC code acts on TH_OVERT#.** It is named as a pin that "cannot be controlled
  directly", with no handler. So the adapter does the shutdown itself; see "Overheat shutdown" below.
- The EC sets `GPU_PRESENT`, which the internal-panel eDP mux path uses, only for vendor `GPU_AMD_R23M`.
  Driving the laptop's own screen from the MXM card may need firmware changes.
- Power pins 52/53 are `GPU_1F3_MUX1` / `GPU_1G3_MUX2` in the EC ("cannot be controlled directly"):
  they go through mainboard switch UC77. With GPU_PCIE_MUX_SEL low they carry GC6_FB_EN3V3 (out) and
  FBVDD_PWRGD (in), and the mainboard ANDs FBVDD_PWRGD with DGPU_PWROK into ALL_GPWRGD (7040 interface
  schematic p.3). The adapter drives pin 53 from PWR_GOOD through R13.
- On Framework's own AMD module, GPIO0_EC is the temperature-fault input, GPIO1_EC is HPD from its PD
  controller, and GPIO2_EC is the AC/DC-mode output. GPIO3_EC is unused.

## EEPROM
`python eeprom/generate_eeprom.py` writes `eeprom/adapter_eeprom.bin` (210 bytes) and lists what is in it;
the script's header explains each setting. The same code reproduces Framework's sample AMD descriptor byte
for byte. The adapter's file has not been tried on hardware. Program it into U3 at address 0:
- with an I2C EEPROM programmer (24C32, 3.3 V) on test pads TP1-TP4, before the first installation; a blank EEPROM leaves the
  card and fans without power; or
- with `framework_tool --flash-gpu-descriptor-file adapter_eeprom.bin` in the laptop. Whether that works on
  a blank module is untested.

## Overheat shutdown
When the card pulls TH_OVERT# low for more than ~0.1 ms, U7 latches and Q3 switches the eFuse off. That
removes the card's main power, and the eFuse's power-good then drops the card's PWR_EN. The card's 5 V and
3.3 V come straight from the laptop and stay on.
- To reset it, shut the laptop down fully for about 10 seconds. The latch clears when VSYS is gone (below
  4.3 V); a restart or sleep may not remove VSYS.
- The laptop can also pull its side of the pin low to ask for less power (Framework's pin table). D2 keeps
  that from reaching the latch.
- If a card holds TH_OVERT# low before its main power is up, it would never start. Leave Q3 unfitted to
  disable the shutdown.
- R40 is 150k, not 10k: a disabled TPS25982 holds PG low only weakly (0.786 V at 26 uA), and U6 needs less
  than 0.8 V to see it as low.

## Placeholders still in the design (TBD)
- U4 F75303M ALERT#/THERM# are open-drain and left unconnected; they need pull-ups only if something
  reads them.
- R14 (DNP): not needed. MXM 3.1 puts the 100k DP_A_HPD pull-down on the module.
- Unconnected by choice: TH_PWM, GPIO0/1/3_EC, DGPU_PWM_SEL, WAKE#, MXM SMB_CLK/DAT, power pins 52/54.
- Cover: the stock cover is too low over the card. The printed replacement (mockup below) is flat inside at
  the 15.3 mm level. With S55B on 1.2 mm that leaves ~5 mm over the inductors and ~8.4 mm over the die
  for the cooler (0.7 mm less under the cover's front lip). See `FRAME_PLAN.md` and `RESEARCH_TODO.md` item 2.
- PWR_LEVEL: U2 (74LVC1G07) pulls the card's PWR_LEVEL low whenever GPIO2_EC is low, i.e. on battery.
  The card must then cut power by at least 20% (MXM 3.1 sec 3.4.14); how much the X-Vision VBIOS actually
  cuts is unknown. Leave U2 unfitted for always-full power.

## What was verified (kicad-cli 10)
- ERC: only "symbol library not in library table" warnings, for the symbols embedded by the generator.
  Connector pins are typed passive, so ERC can't catch direction mistakes.
- Netlist: every PCIe/DP lane, sideband net, power rail, eFuse pin and fan net was checked against the
  intended pins.
- Not verified: the schematic drawing's layout in detail (the PDF has only been looked over as a whole),
  and anything electrical or physical on hardware.

## Evidence for the PCIe direction
MXM lane names are system-relative: host PEX_TX -> MXM PEX_TX, MXM PEX_RX -> host PEX_RX.
Sources: a-little-wifi's frmw-16-MXM-E-port and mxm-immobilizer, the community board, and XPModder's IO
module for the Framework side. Confirmed by MXM 3.1 Table 3.6, and on the Framework side by the 7040
interface schematic: host->module lanes are PEG_CTX_C_GRX_* (already AC-coupled on the mainboard), so
R20-R35 stay 0R and the adapter's C10-C25 couple the card's TX.

## PCB: routed draft (not for fab)
`fw16_mxm_adapter.kicad_pcb` is made by three scripts, run in this order with KiCad's Python (it has the
`pcbnew` module):
- `generate_pcb.py`: outline and parts. The positions and the outline live in `layout.py`, which the frame
  generator uses too.
- `route_pcb.py`: all tracks, vias and copper areas (about a minute). The PCIe and DisplayPort pairs follow
  fixed paths from `routes_hs.py`; the slow signals are found by a small router.
- `check_routes.py`: the checks KiCad's own rule check doesn't make (listed under "Routing" below).

`estimate_loss.py` estimates the PCIe loss of the routed board ("PCIe loss estimate" below).

`fw16_mxm_adapter_pcb_draft.pdf` shows the board without KiCad, one layer per page. It is laid out for the
printed bottom frame below.

Placement:
- Outline: Framework's RX 7700S module board (from `reference/fw_7700s_board_outline.csv`), extended on the
  left, at the rear (to the printed frame's rear wall, which sits 3.7 mm further back) and at the front-left for the MXM socket. 1.2 mm, 6
  copper layers on JLCPCB's JLC06121H-3313 stackup (trace widths in `RESEARCH_TODO.md` item 4).
- Placed: J1/J2 interposers at the 7700S position, J3 along the left edge with the card extending across the
  bay, J4/J5 fan connectors at the 7700S positions and orientation (checked against Framework's model),
  a screw hole and a rear insert at the 7700S fixings.
- All other parts (positions in `layout.py`, `PLACE`):
  - Main power runs along the front-left strip, in front of the card, where the tall parts fit:
    J2 (VSYS) -> C1 -> D1 -> U1 (eFuse) -> C4 -> J3's power pins.
  - The PCIe and DisplayPort capacitors sit at J3's inner pin row, in lane order. The PCIe TX links (R20-R35)
    sit just outside them, which leaves room for the vias that take TX under the socket to J3's outer row.
  - The EEPROM (U3) and fan sensor (U4) are in the front-right strip. The sensor's remote diodes are under
    the card's VRM (Q1) and memory (Q2).
- Height under the card: 2.7 mm. `generate_pcb.py` checks every part against the X-Vision card's back, using a
  map read off a photo (about +-1 mm) and package maxima. The least clearance is 0.3 mm (C2, C3). Another card
  may have tall parts elsewhere. Nothing over 0.6 mm sits under the four GPU cooler screws.
- Card size: laid out for a Type B card (82 x 105). A Type A card (82 x 70) fits the same socket and the
  same two hold-downs (H3/H4, 66 mm from the finger edge, which is also where Type B cards have their side
  holes), so one board takes either; its far edge is marked on the drawing. Type A cards are limited to
  about 55-60 W.
- User layers: the MXM card outline, the interposer stiffener keep-out (4.45 mm tall; the card must not
  overlap it), and the printed frame's inner walls and cover bosses.
- Why a new frame: in the stock shell the socket's rear end overruns the rear wall (the card is pinned
  behind the interposer stiffener), and card plus socket need ~109.7 mm across where the cover-screw
  bosses leave 107.05 mm (`FRAME_PLAN.md`).

### Routing
All connections are made. Nothing has been built, and the fast signals have only been estimated
with hand formulas, not simulated in a field solver.
- Layers: L1 and L6 carry fast pairs and main power; L2 and L5 are solid ground; L3 carries the PCIe RX and
  DisplayPort crossings and 5 V; L4 carries 3.3 V, part of VSYS and slow signals. Free areas are ground.
- J1's lanes come out in the opposite order to J3's, so every pair changes layer to cross the others:

  | Pairs | Path | Vias per trace | Length |
  |---|---|---|---|
  | PCIe TX (host -> card) | L6, then L1 through R20-R35, then L6 under the socket to its outer row | 4 | 96-113 mm |
  | PCIe RX (card -> host) | L1, then L3, then L1 through C10-C25 | 2 | 92-98 mm |
  | REFCLK | L6, L1 | 2 | 98 mm |
  | DisplayPort lanes | L6, L3, L1 through C26-C33 | 3 | 114-126 mm |

- P and N of every PCIe, REFCLK and DisplayPort lane pair match within 0.03 mm. Widths are for 85 ohm (JLCPCB's
  calculator, `RESEARCH_TODO.md` item 4), DisplayPort included.
- The inner copper is opened up round the fast vias (0.29 mm from the pad on average, up to 0.3 mm by design) to cut
  their capacitance; less where another fast trace needs the ground.
- Every fast trace has unbroken ground on the layer(s) it refers to. 44 of the 124 fast vias have no ground via
  within 1 mm (worst 3.7 mm), because there was no room.
- Main power is at least the equivalent of 9.8 mm of 1 oz copper at the places checked, for up to 9.9 A.
- KiCad's rule check (0.1 mm clearance, 0.4/0.2 mm vias, 0.3 mm to the edge) finds no unconnected pads and no
  clearance errors, and the board matches the schematic. What it still lists is expected: J1/J2 share one origin,
  so their courtyards overlap and their locating holes sit inside each other's; and J4's courtyard overlaps J3's.

### PCIe loss estimate
From `estimate_loss.py`, worst of the 16 lanes, for ordinary FR4. "Good" and "poor" are the assumed spread of material,
copper roughness, impedance and contacts. The laptop's mainboard loss is unknown.

| | PCIe 3.0 (4 GHz) | PCIe 4.0 (8 GHz) |
|---|---|---|
| Adapter board loss, expected (good to poor) | 4.1 dB (3.3-4.9) | 7.0 dB (5.8-8.2) |
| Limit for the whole path, chip to chip | 22 dB | 28 dB |
| Left for the mainboard after chip package, card and contacts | 7.1 dB (8.3-5.6) | 6.5 dB (8.4-3.8) |
| About how much FR4 trace that is | 7-8 inches | 4-5 inches |

- PCIe 3.0 x8 is the realistic target. PCIe 4.0 is borderline: it may work, but should not be counted on.
- TX (laptop to card) is the weaker direction, with reflections up to about -12 dB from its pads and
  four vias per trace.
- Crosstalk is not modelled. Neighbouring pairs are 0.3 mm or more apart except for short stretches (up to ~6 mm).
- Limits: [Astera Labs' summary of the PCIe budgets](https://www.asteralabs.com/insights/pci-express-5-0-architecture-channel-insertion-loss-budget/).
  The line loss was compared with [AMD's FR4 table](https://docs.amd.com/r/en-US/ug863-versal-pcb-design/Material-Properties-and-Insertion-Losses).
  Amphenol lists its [MXM 3.0 sockets](https://www.digikey.in/en/product-highlight/a/amphenol-fci/pcie-connectors) up to
  PCIe 3.0 speed; no PCIe 4.0 rating was found for the Foxconn socket used here.

## Printed bottom frame and top cover (mockups)
`generate_frame.py` takes Framework's bottom frame out of their graphics-module STEP and changes the
inside for this adapter:
- lengthened by 3.7 mm at the rear over the full width, so the socket's rear end fits and there is
  room behind the card for heat pipes;
- the cover-screw bosses moved outboard;
- a few small features removed.

It checks the result against the board, socket and card, and writes `mechanical/printed_frame_mockup.step`
and `.stl`, with renders in `mechanical/preview/`. It is not for print yet: `FRAME_PLAN.md` has the
changes, the fit check and what to check first (the laptop's clearance behind the longer rear, among others).

`generate_cover.py` does the same for Framework's top cover, which spans the rear strip: 3.7 mm longer at the
rear, the roof between the hinges raised from 11.6 to 16.7 mm (flat inside at 15.3 mm), the front wall opened
over the card, and the screw ears moved to the new bosses. It writes `mechanical/printed_cover_mockup.step` and
`.stl`. The taller roof may limit how far the screen tilts back; this has not been checked on a laptop.
The frame and cover files are CC BY 4.0, credited to Framework Computer (`mechanical/README.md`).

## Still to do
`RESEARCH_TODO.md` lists only the open work: the laptop and frame checks, the cooler, fan
speed under load, checks before fab, bring-up checks and the questions still to send.

`generate_schematic.py` regenerates the schematic (python3 generate_schematic.py out.kicad_sch);
edit it, or have Claude Code edit it, instead of hand-editing the .kicad_sch.

## License
Copyright PCModder803 2026.

This source describes Open Hardware and is licensed under the CERN-OHL-S v2 (see `LICENSE`).
You may redistribute and modify this source and make products using it under the terms of the
CERN-OHL-S v2 (https://ohwr.org/cern_ohl_s_v2.txt). This source is distributed WITHOUT ANY EXPRESS OR
IMPLIED WARRANTY, INCLUDING OF MERCHANTABILITY, SATISFACTORY QUALITY AND FITNESS FOR A PARTICULAR
PURPOSE. Please see the CERN-OHL-S v2 for applicable conditions.

Exceptions: `mechanical/` holds a modified version of Framework Computer's bottom frame and is licensed
CC BY 4.0 (see `mechanical/README.md`). `reference/fw_7700s_board_outline.csv` is also derived from
Framework's CC BY 4.0 model and credits it in its header.
