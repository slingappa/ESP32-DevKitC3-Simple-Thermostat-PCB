#!/usr/bin/env python3
"""
make_v5_pcb.py — Add v5 PCB from v4, swapping display:
  DS2: ILI9341_3p2  → ILI9488_3p5  (uses ST7796S_4in_SPI_Touch_Module_14P footprint,
                                      same 14-pin 2.54mm SPI+touch module)
  DS3: ILI9341_2p8  → removed
  DS1: ST7796S 4"   → unchanged (unpopulated alternate)

DS1 is already correctly placed and netted at (197.5, 131.94) rot=90.
DS2 replacement: clone DS1 footprint, place at same position as old DS2 (108.5, 129.0),
assign ref=DS2, keep identical net assignments.

Run with KiCad's Python:
  /Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3.9 make_v5_pcb.py
"""

import sys, os, shutil
sys.path.insert(0, "/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/lib/python3.9/site-packages")
import pcbnew

PCB_DIR = os.path.dirname(os.path.abspath(__file__))
SRC_PCB = os.path.join(PCB_DIR, "ESP32-DevKitC3-Simple-Thermostat-PCB_v4.kicad_pcb")
DST_PCB = os.path.join(PCB_DIR, "ESP32-DevKitC3-Simple-Thermostat-PCB_v5.kicad_pcb")

FP_LIB = "/Users/redpanda/git_personal/ESP32-DevKitC3-Simple-Thermostat-PCB/pcb"

def mm(v): return pcbnew.FromMM(v)

print("Loading v4 PCB...")
shutil.copy(SRC_PCB, DST_PCB)
board = pcbnew.LoadBoard(DST_PCB)

# ── Remove DS2 (ILI9341_3p2) and DS3 (ILI9341_2p8) ──────────────────────────
to_remove = []
for fp in board.GetFootprints():
    if fp.GetReference() in ("DS2", "DS3"):
        to_remove.append(fp)
for fp in to_remove:
    print(f"  Removing {fp.GetReference()} ({fp.GetFPIDAsString()})")
    board.Remove(fp)

# ── Add DS2 as ILI9488 (clone DS1's footprint) ───────────────────────────────
ds1 = None
for fp in board.GetFootprints():
    if fp.GetReference() == "DS1":
        ds1 = fp
        break

if ds1 is None:
    raise ValueError("DS1 not found in board")

fid = ds1.GetFPID()
print(f"  DS1 footprint: {fid.GetUniStringLibNickname()}:{fid.GetUniStringLibItemName()}")

# Duplicate DS1 in-place (footprint is embedded in PCB, no external lib needed)
ds2_fp = ds1.Duplicate(False)
ds2_fp = pcbnew.Cast_to_FOOTPRINT(ds2_fp)

# Configure DS2
ds2_fp.SetReference("DS2")
ds2_fp.SetValue("ILI9488_3p5_320x480")

# Place at same position/rotation as original DS2 was (108.5, 129.0, rot=90)
# DS2 was on B.Cu layer (back), rot=90
DS2_X, DS2_Y = 108.5, 129.0
ds2_fp.SetPosition(pcbnew.VECTOR2I(mm(DS2_X), mm(DS2_Y)))
ds2_fp.SetOrientationDegrees(90.0)
ds2_fp.SetLayer(pcbnew.B_Cu)

# Assign nets — same as DS1 (identical pinout)
net_info = board.GetNetInfo()
nets_by_name = net_info.NetsByName()

pad_net_map = {
    "1":  "+5V",
    "2":  "GND",
    "3":  "CS_9",
    "4":  "TFT_REST",
    "5":  "DC_11",
    "6":  "MOSI_12",
    "7":  "SCK_13",
    "8":  "TFT_LED",
    "9":  "MISO_21",
    "10": "SCK_13",
    "11": "T_CS_47",
    "12": "MOSI_12",
    "13": "MISO_21",
    "14": "TOUCH_IRQ",
}

assigned = 0
for pad in ds2_fp.Pads():
    num = pad.GetNumber()
    if num in pad_net_map:
        net_name = pad_net_map[num]
        if net_name in nets_by_name:
            pad.SetNet(nets_by_name[net_name])
            assigned += 1
        else:
            print(f"  WARNING: net {net_name} not found for pad {num}")

print(f"  DS2 (ILI9488_3p5): placed at ({DS2_X}, {DS2_Y}) rot=90, {assigned} pads netted")
board.Add(ds2_fp)

# ── Save ─────────────────────────────────────────────────────────────────────
board.SetFileName(DST_PCB)
pcbnew.SaveBoard(DST_PCB, board)
print(f"\nSaved: {DST_PCB}")
print("Footprints on board:")
for fp in sorted(board.GetFootprints(), key=lambda f: f.GetReference()):
    ref = fp.GetReference()
    if ref.startswith('DS'):
        pos = fp.GetPosition()
        print(f"  {ref}: {fp.GetValue()} at ({pcbnew.ToMM(pos.x):.1f},{pcbnew.ToMM(pos.y):.1f}) layer={fp.GetLayerName()}")
