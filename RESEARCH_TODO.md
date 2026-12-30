# Still to do

Only open work is listed here. Finished work is in the design files and the git history; the facts the
open items rely on are under "Reference" at the end. Files under `reference/evidence/` and
`reference/framework_pcb_ref/`, and the Framework and community files in `reference/` (the mainboard
schematic, the graphics-module STEP and the community board), are kept locally and not published here.

Coordinates everywhere (`layout.py`): u across the bay, v toward the laptop edge, origin midway between
the two interposer screws, h above the adapter board's underside. They come from Framework's
graphics-module STEP (`FW_GRAPHICS_MODULE_REF_00-1.stp`, FrameworkComputer/ExpansionBay, CC BY 4.0).

## Before ordering anything

### 1. Laptop clearance around the longer frame and taller cover
The printed frame puts the module's rear face 3.7 mm further back (v -94.45). Check on the laptop that
the lid and hinge clear it at every angle and that the module still slides in and out. The printed cover is
also 5.1 mm taller than stock between the hinges (h 16.7, v -94.3..-71): check how far the screen still
tilts back. Details and the other frame checks: `FRAME_PLAN.md`, "Open checks before
printing".

### 2. Cooler for the bare card
- Needs a heatsink / heat-pipe or vapor-chamber assembly on the GPU die, the four GDDR6 chips (pads),
  the 9 power stages along the edge opposite the fingers (and the inductors if possible), and the side
  regulators near U2301 / U2302. It must fit under the printed flat cover and reach the two fans.
- Plan: Alpha Novatech vapor chamber + heatsink. Heat pipes: 4 x 6 mm sintered-wick pipes flattened to
  ~3 mm (2 per fan) or 3 x 8 mm flattened to ~3.5 mm; total derated Qmax at least ~150 W. Sintered wick
  only, because the laptop's orientation varies.
- Mount on the four holes round the GPU (standard MXM pattern) with a backplate or spring screws;
  nothing on the card's back blocks a thin backplate.
- Room (S55B on a 1.2 mm board, cover flat at 15.3 mm): ~8.4 mm above the die, ~5.0 mm above the
  inductors, 0.7 mm less under the cover's front lip (h 14.6, v -72.2..-68.1), 5.1 mm between the card's rear edge and the rear wall.
- It must also clear C1/C4 (4.0 mm tall) in the front-left strip. The stock 7700S heatsink
  sits ~5-6 mm above the board's underside over the front-left strip.

### 3. Check before the PCB goes to fab
- Type A cards: H3/H4 (66 mm from the finger edge) are taken to suit both types. Confirm on a Type A
  card or the MXM mechanical drawing.
- Check the real gap under the card with a caliper once a socket is in hand: C2 and C3 have only ~0.3 mm. If the
  GPU cooler needs a backplate, it must share the 2.7 mm gap with the parts under it (item 2).
- U1 has 0.2 mm vias in its exposed pads (TI's pattern): order them filled or tented, so solder doesn't drain away.
- Order ENIG: Framework's drawing asks for gold contact pads under the interposers.
- J3 and the Framework inserts are unlikely to be in JLCPCB's assembly library: source them separately
  or hand-solder.
- Re-run JLCPCB's impedance calculator with the final stackup (they revise their tables).

## PCB

### 4. Signal checks on the routed board
The board is routed (`README.md`, "Routing"), but the fast signals have only been checked by geometry.
- PCIe loss estimate (`README.md`): PCIe 3.0 x8 is realistic, 4.0 borderline. Still open: the mainboard's own loss
  (question 7.7), crosstalk, and a field-solver check of the vias and pads.
- Widen the ground clearance round the TX and RX vias from 0.16 to about 0.3 mm where there is room. The estimate gives
  TX reflections of about -12 instead of -9 dB; check that the ground under the traces stays unbroken.
- Find out how to hold the link at PCIe 3.0 (BIOS or driver setting) in case 4.0 trains but is unstable.
- For a build aimed at 4.0: a low-loss laminate, or a redriver in a later revision.
- 44 of the 124 fast vias have no ground via within 1 mm; the worst are TX5 and RX5 near J3 (3.7 mm).
- DisplayPort is routed at 85 ohm with the PCIe widths. Decide whether that is acceptable; 100 ohm on L1 would be
  4.69 mil width / 8 gap.
- Add 35 V MLCCs by C1/C4 if the eFuse output needs more than the two 47 uF tantalums.
- Get a second person to review the board before it is ordered.

Facts for these checks:
- Stackup: JLCPCB JLC06121H-3313, 6 layers, 1.2 mm (finished 1.14 mm +-10 %):
  L1 1 oz | 3313 prepreg 0.0994 mm (Er 4.1) | L2 0.5 oz | core 0.35 mm (Er 4.6) | L3 0.5 oz |
  2116 prepreg ~0.11 mm (Er 4.16) | L4 0.5 oz | core 0.35 mm | L5 0.5 oz | 3313 prepreg 0.0994 mm | L6 1 oz.
- Trace widths used, 85 ohm differential, from JLCPCB's calculator (mil; mask Er 3.8): L1 (ref L2) and L6
  (ref L5) 6.76 width / 8 gap, or 5.63 / 5 where tight; L3 (ref L2 and L4) 6.16 / 8.
- P/N swaps within a PCIe pair are tolerated; lane order must match (forum t/74018 post 173).
- R20-R35 stay 0402 pads (0R now) in case host-side caps are ever needed.
- J1 and J2 share one origin, so they must stay at the same XY.

### 5. Fan speed under load
The EC does not use the adapter's sensor for fan speed (`README.md`, "How the FW16 EC handles the bay").
The EEPROM keeps the fans at 1500 rpm or more, which is not enough for a 100 W card. Needed: a small
program on the laptop that raises the fans with the card's temperature, or a supported way from Framework
(question 7.2).

## On the first build

### 6. Bring-up checks
- Board ID: R1/R2 330k should read as BOARD_VERSION_12. Measure the voltage across R1 with the laptop
  on and check what the EC detected with `framework_tool`; swap R1/R2 if needed. (A wrong ID is
  harmless: the EC just never powers the module.) The forum's original poster's boards always passed with
  330k.
- x8 reset: with an x8 descriptor the BIOS may drop PEX_RST# after POST (forum t/74018 posts 201-203).
  If the card drops off the bus, remove R41 and fit R42 (PEX_RST# from power pin 52, EC's EXT_SSD1_RST#,
  SSD-mode descriptors only; costs DP_A AUX). Whether SSD mode can still run the card at x8 is unknown.
- EEPROM: flash it, then check with `framework_tool` that the EC accepts it and that both fans run.
- Before fitting the card, check that PWR_SRC comes up. Then check that the card doesn't hold TH_OVERT# low
  before its main power is on; if it does, the overheat latch keeps it off (remove Q3 to test).
- Pull TH_OVERT# low (J3 pin 20): PWR_SRC and the card's PWR_EN must go off within 500 ms and stay off, then
  come back after a full laptop shutdown. Pulling the host's side low (J1 pin 65) must not trip it.
- PWR_LEVEL: measure how much power the card drops to on battery (MXM requires at least 20 %).
- Dump the VBIOS (U5 on the card's back is probably its flash) and read its display-connector table,
  for route B below.

## Questions still to send

### 7. Framework
1. What does ALL_GPWRGD gate on the APU side, and does Framework's AMD module tie FBVDD_PWRGD (pin 53)
   to its power-good?
2. Is there a supported way for a third-party module's temperature sensor to drive the bay fans?
3. Does the BIOS use the EC's GPU_PRESENT flag (set only for vendor GPU_AMD_R23M) to decide whether to
   offer the internal-panel eDP mux? What does a third-party module need to use it?
4. What link rate and features does the internal panel need on DP_A (lanes, HBR2/HBR3, PSR)?
5. What does the laptop do when a module pulls GPU_TH_OVERT# (signal pin 65) low, and when does it pull it
   low itself? The published EC code has no handler.
6. What voltage and resistor value are the ID0/ID1 pull-ups? (On EC sheet 58, not in the published PDF.
   3.3 V through 100k into 330k would give 2.53 V, above the 2040-2197 mV window, so one of the two
   differs.)
7. How much PCIe loss does the mainboard have up to the Expansion Bay connector (dB at 4 and 8 GHz), and how
   much may a module add? Can the bay's link be held at PCIe 3.0?

### 8. X-Vision
1. With PWR_LEVEL pulled low, what power does the card drop to?
2. Which MXM DP ports (A-F) are live, and could a VBIOS with eDP on DP_A be made? (They said
   2026-11-04: "currently only DP is available"; eDP uncertain.)

## Displays

### 9. Internal panel
- Route A (baseline, no firmware changes): the eDP mux stays on the APU; the iGPU drives the panel and
  the card renders over PCIe (Windows hybrid graphics / Linux PRIME). Needs only AMD's driver to install
  on the card.
- Route B (card drives the panel through the mux): needs all of
  - the EC to report the module present: EEPROM vendor byte GPU_AMD_R23M (makes the laptop treat it as
    Framework's RX 7700S; untested side effects) or a custom EC build;
  - the BIOS / AMD driver to accept the switch for this card (question 7.3);
  - the card's VBIOS to define DP_A as eDP. The FW16 BIOS has no MXM System Information Structure, so
    the card uses its VBIOS defaults (MXM 3.1 sec 3.4.6). Unlikely with the stock VBIOS; a plain-DP
    source may light some eDP panels, without panel power sequencing, backlight or PSR.
- The schematic supports both: DP_A, HPD and PNL_* go to J3, and the descriptor sets GPU_PCIE_MUX_SEL LOW.

### 10. External displays (later revision)
- Through the laptop's USB-C ports: driven by the iGPU, as in route A. Works with no extra hardware.
- From the card directly: a connector fed from a second MXM DP port (DP_B). The shell's rear opening is
  a USB-C cutout (8.6 x 3.25 mm, centred, 2.4-5.65 mm above the board's underside), so the no-cutting
  option is USB-C DP alt mode: PD controller, lane/orientation mux, VBUS/VCONN and SBU/AUX. VBUS comes
  out of the 5V_ALW budget (2.5 A), which the card may already use in full. A top-mount receptacle on
  the 1.2 mm board would sit ~1.2 mm low. Not in the schematic; needs the live DP port first
  (question 8.2).

## Reference: facts the open items rely on

### Card (X-Vision RX 6600 XT, board EM23G V1.1)
- TDP 105 W, total board power 100 W, 82 x 105 mm (Type B), 0-55 C. Ships bare, no cooler.
- VSYS: 100 W is 5.0 A at 20 V and 6.6 A at 15.2 V, under the eFuse's 9.9 A and the host's 10.5 A.
- Heights (caliper): card PCB 1.35 mm; back-side polymer caps 1.8 mm (the tallest back parts); front
  parts up to 5.05 mm above the PCB (the R15/R33 VRM inductors); die top 1.67 mm above the PCB; bare
  card 8.2 mm overall.
- Photos: `reference/card_photos/xvision_rx6600xt_*.jpg`.

### Height stack (S55B on 1.2 mm, printed cover flat at 15.3 mm above the board's underside)
- S55B: 5.5 mm overall, 2.7 mm from PCB to card underside (Critical Link's MXM connector wiki; Foxconn's
  sheet gives only the overall height). No active socket with a smaller gap was found.
- Card underside 3.9 mm, die top 6.92 mm, inductor tops 10.3 mm above the board's underside.
- Shell (measured 2026-11-06, `reference/card_photos/1000010391.jpg`, `1000010392.jpg`): 15.3 mm from
  the board's underside to the ceiling over the fans; the stock cover is lower over the card, hence the
  printed flat cover. The user accepts that the taller cover may limit how far the screen tilts back.
- Cover material: PC, ASA, nylon or PA12, not PLA; PETG marginal next to a 100 W card.

### Board and fixings
- 1.2 mm, as Framework's boards; the interposer screw length is set by Framework's parts. Framework's
  PCIe riser ("EFXDP1 RISER_V04", `reference/card_photos/1000010416.jpg`) is 1.6 mm with the same
  inserts, so 1.6 mm is a working fallback at the cost of 0.4 mm height.
- Insert ES00000NY00: brass, SMD solder, flange 4.0 mm dia x 0.6 mm, barrel 2.5 mm dia x 1.1 mm, M2,
  1.7 mm overall. No land pattern given.
- Interposer screws 16.65 mm apart (Framework's drawing and model).
- Outline, stiffener, walls, fixings, card and socket positions: `layout.py` (from Framework's model and
  Foxconn's AS-series sheet).
- Height limits on Framework's expansion-bay board drawing: 5.0 mm on the board, 2.5 mm in the
  interposer zone. The stiffener rises 4.45 mm above the board top; its spring screws reach 5.16 mm.

### MXM 3.1 spec (v3.1 r1.0)
- J3 pinout: all 278 pins match Tables 3.2/3.3. PEX_TX is the host's output (Table 3.6).
- DC-blocking caps for PCIe TX and RX and every DP lane and AUX go on the system board (sec 3.4.4,
  3.4.5): C10-C25 and C26-C35.
- Power (Table 3.5): PWR_SRC 7-20 V up to 10 A, never below 6.5 V or above 22 V peak; 5V 2.5 A and
  3V3 2.0 A maximum.
- Sequencing (sec 3.4.1-3.4.3): PWR_EN only after all rails are in tolerance, PWR_GOOD within 90 ms of
  PWR_EN, PEX_RST# released only after PWR_GOOD.
- PWR_LEVEL (sec 3.4.14): 100k pull-up on the module; pulled low, the module cuts power by at least 20 %
  within 50 ms.
- The card's GPU temperature sensor answers at 0x4C, 0x4F, 0x2B or 0x19 on its SMBus, separate from the
  F75303 (0x4D) on the ALW bus.

### FW16 mainboard (7040 interface schematic, kept locally)
- Pins 52/53/54 in GPU mode: GC6_FB_EN3V3 (out), FBVDD_PWRGD (in, ANDed with DGPU_PWROK into
  ALL_GPWRGD), EXT_SSD2_CLK_REQ# (SSD mode only). Through switch UC77, selected by GPU_PCIE_MUX_SEL.
- Host->module PCIe lanes are AC-coupled on the mainboard (PEG_CTX_C_GRX_* net names).
- PWR_EN is a 1.8 V APU GPIO (forum t/74018 post 233); U6 handles it.
- Pull-ups the mainboard expects on the module (I2C, GPU_ALERT#, DGPU_PWROK, TH_OVERT#) are all present.
- Not in the published PDF: ID0/ID1 pull-ups (sheet 58), the PCIe caps (sheet 6), the eDP mux
  (sheet 39), ALL_GPWRGD on the APU side (sheet 10).

### Forum thread t/74018 (JJ-Shapiro's earlier adapter)
No MXM card was ever enumerated there. Useful: board IDs from `framework_tool` (12,12) = DualInterposer;
330k to GND on both IDs reads (12,12); the EC reads the EEPROM once at EC boot; a public archived copy of
the MXM 3.1 spec is linked in post 292.
