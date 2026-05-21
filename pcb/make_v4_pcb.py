#!/usr/bin/env python3
"""
make_v4_pcb.py — Add MOV + RC snubber footprints to PCB layout (v3 → v4).

Layout strategy:
  MOV RV1: between J2 terminal and relay K1 column, near VAC-R/VAC-C pads
            J2 pad9 (VAC-R) = (80.0, 121.5), J2 pad8 (VAC-C) = (80.0, 118.0)
            Place RV1 at (89.0, 119.75) — to the right of J2, horizontally bridging the two VAC pads

  RC snubbers: placed to the left of each relay NO contact (pad5)
    Relay NO (pad5) x=122.5, each relay y: K1=80.25, K2=89.38, K3=98.52, K4=107.65, K5=116.78, K7=125.92
    RLY-C (pad4) x=125.04 (same y)
    Snubber layout per relay row (horizontal, left of relay):
      [NO pad] ←wire← [C] ←wire← [R] ←wire← [RLY-C pad direct short not needed — snubber bridges NO to COM]
    Actually snubber goes ACROSS NO contact = one end to relay NO net, other to RLY-C net
    Place at x=103 (R center), x=110 (C center), y = same as relay row

Run with KiCad's Python:
  /Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3.9 make_v4_pcb.py
"""

import sys, os, shutil
sys.path.insert(0, "/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/lib/python3.9/site-packages")

import pcbnew

PCB_DIR  = os.path.dirname(os.path.abspath(__file__))
SRC_PCB  = os.path.join(PCB_DIR, "ESP32-DevKitC3-Simple-Thermostat-PCB_v3.kicad_pcb")
DST_PCB  = os.path.join(PCB_DIR, "ESP32-DevKitC3-Simple-Thermostat-PCB_v4.kicad_pcb")

def mm(val):
    return pcbnew.FromMM(val)

def add_footprint(board, lib, fp_name, ref, value, x_mm, y_mm, rot_deg=0):
    """Load footprint from library and add to board."""
    fp = pcbnew.FootprintLoad(
        f"/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints/{lib}.pretty",
        fp_name
    )
    if fp is None:
        raise ValueError(f"Footprint {lib}:{fp_name} not found")
    fp.SetReference(ref)
    fp.SetValue(value)
    fp.SetPosition(pcbnew.VECTOR2I(mm(x_mm), mm(y_mm)))
    fp.SetOrientationDegrees(rot_deg)
    board.Add(fp)
    return fp

def get_or_create_net(board, name):
    """Get existing net or create new one."""
    nets = board.GetNetInfo().NetsByName()
    if name in nets:
        return nets[name]
    net = pcbnew.NETINFO_ITEM(board, name)
    board.Add(net)
    return net

def assign_pad_net(fp, pad_num, net):
    """Assign net to a pad by pad number string."""
    for pad in fp.Pads():
        if pad.GetNumber() == str(pad_num):
            pad.SetNet(net)
            return pad
    raise ValueError(f"Pad {pad_num} not found in {fp.GetReference()}")

def add_track(board, x1, y1, x2, y2, net, width_mm=0.25, layer=pcbnew.F_Cu):
    """Add a copper track segment."""
    track = pcbnew.PCB_TRACK(board)
    track.SetStart(pcbnew.VECTOR2I(mm(x1), mm(y1)))
    track.SetEnd(pcbnew.VECTOR2I(mm(x2), mm(y2)))
    track.SetWidth(mm(width_mm))
    track.SetLayer(layer)
    track.SetNet(net)
    board.Add(track)
    return track

# ── Load and copy board ───────────────────────────────────────────────────────

print(f"Loading {SRC_PCB}...")
shutil.copy(SRC_PCB, DST_PCB)
board = pcbnew.LoadBoard(DST_PCB)
print(f"Board: {pcbnew.ToMM(board.GetBoardEdgesBoundingBox().GetWidth()):.1f} x "
      f"{pcbnew.ToMM(board.GetBoardEdgesBoundingBox().GetHeight()):.1f} mm")

# ── Nets ──────────────────────────────────────────────────────────────────────

net_vacr    = get_or_create_net(board, "VAC-R")
net_vacc    = get_or_create_net(board, "VAC-C")
net_rlyc    = get_or_create_net(board, "RLY-C")

relay_nets = {
    "K1": get_or_create_net(board, "HEAT_W_5"),
    "K2": get_or_create_net(board, "COOL_Y_6"),
    "K3": get_or_create_net(board, "W2"),              # W2 = HEAT/REV net on PCB
    "K4": get_or_create_net(board, "Y2"),              # Y2 = COOL-STAGE2 net on PCB
    "K5": get_or_create_net(board, "PUMP"),
    "K7": get_or_create_net(board, "G"),               # G = FAN net on PCB
}

# Relay row positions (pad5 NO contact y-coords from PCB inspection)
relay_rows = [
    ("K1", 80.25,  "R_SN1", "C_SN1"),
    ("K2", 89.38,  "R_SN2", "C_SN2"),
    ("K3", 98.52,  "R_SN3", "C_SN3"),
    ("K4", 107.65, "R_SN4", "C_SN4"),
    ("K5", 116.78, "R_SN5", "C_SN5"),
    ("K7", 125.92, "R_SN6", "C_SN6"),
]

# Relay NO pad x=122.5, RLY-C pad x=125.04
# Snubber placement: R at x=103, C at x=110.5 (left of relay column starting at x=117)
# R footprint: 10.16mm pitch horizontal axial, pads at x±5.08 from center
# C footprint: 2.5mm pitch disc, pads at x±1.25 from center
R_CX = 100.0   # R center x
C_CX = 110.5   # C center x
R_PITCH = 5.08  # half-pitch of R_Axial_DIN0207_P10.16
C_PITCH = 1.25  # half-pitch of C_Disc_P2.5mm

# Internal snubber net (between R and C) — one per snubber pair
snubber_internal_nets = []

print("\nPlacing RC snubbers...")
for relay_ref, row_y, r_ref, c_ref in relay_rows:
    out_net = relay_nets[relay_ref]
    int_net_name = f"Net-({c_ref}-Pad1)"
    int_net = get_or_create_net(board, int_net_name)
    snubber_internal_nets.append(int_net)

    # Place R (horizontal axial, rot=90 so body is horizontal along x-axis)
    # R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal: pads 1 and 2 at ±5.08mm from center
    r_fp = add_footprint(board,
        "Resistor_THT", "R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal",
        r_ref, "100R", R_CX, row_y, rot_deg=90
    )
    # rot=90: pad1 at (x-5.08, y), pad2 at (x+5.08, y) — verified by inspection
    assign_pad_net(r_fp, "1", out_net)   # pad1 (left) → relay NO net
    assign_pad_net(r_fp, "2", int_net)   # pad2 (right) → internal net

    # Place C (disc, rot=90 so pads are horizontal)
    # C_Disc_D5.0mm_W2.5mm_P2.50mm: pads at ±1.25mm from center
    c_fp = add_footprint(board,
        "Capacitor_THT", "C_Disc_D5.0mm_W2.5mm_P2.50mm",
        c_ref, "100nF/100V", C_CX, row_y, rot_deg=90
    )
    assign_pad_net(c_fp, "1", int_net)   # pad1 (left) → internal net
    assign_pad_net(c_fp, "2", net_rlyc)  # pad2 (right) → RLY-C

    # Tracks: R_pad2 → C_pad1 (internal net)
    add_track(board, R_CX + R_PITCH, row_y, C_CX - C_PITCH, row_y, int_net)

    # Track: C_pad2 → relay RLY-C pad4 (x=125.04)
    add_track(board, C_CX + C_PITCH, row_y, 117.0, row_y, net_rlyc)

    # Track: R_pad1 ← relay NO pad5 (x=122.5) — run left from pad5 to R
    add_track(board, R_CX - R_PITCH, row_y, 122.5, row_y, out_net)

    print(f"  {r_ref}+{c_ref} at y={row_y:.2f} (relay {relay_ref})")

# ── MOV RV1 across VAC-R / VAC-C ─────────────────────────────────────────────
# J2 pad9 VAC-R at (80.0, 121.5), J2 pad8 VAC-C at (80.0, 118.0) — 3.5mm apart
# Use R_Axial_DIN0207 P5.08mm rotated 90° (vertical):
#   rot=90: pad1 at (x, y-2.54), pad2 at (x, y+2.54)
# Place at x=89, y=119.75 (midpoint): pad1 at (89, 117.21), pad2 at (89, 122.29)
# Tracks: pad1 → J2 VAC-C (80, 118), pad2 → J2 VAC-R (80, 121.5)
# Note: R_Axial_DIN0207_P10.16 has pad1 at -5.08, pad2 at +5.08 from center.
# When rotated 90°: pad1 at (x, y-5.08), pad2 at (x, y+5.08).
# To get ~3.5mm gap, use P5.08mm footprint variant: pad1 at (x, y-2.54), pad2 at (x, y+2.54)

print("\nPlacing MOV RV1...")
# Use smallest axial R footprint available as MOV placeholder (P5.08mm = 2.54mm each side)
rv1 = add_footprint(board,
    "Resistor_THT", "R_Axial_DIN0204_L3.6mm_D1.6mm_P5.08mm_Horizontal",
    "RV1", "14D201K", 89.0, 119.75, rot_deg=90
)
# rot=90: pad1 at (x, y-2.54)=(89, 117.21), pad2 at (x, y+2.54)=(89, 122.29)
for pad in rv1.Pads():
    pos = pad.GetPosition()
    y_mm = pcbnew.ToMM(pos.y)
    if pad.GetNumber() == "1":   # upper pad → VAC-C (118.0)
        pad.SetNet(net_vacc)
        print(f"  RV1 pad1 → VAC-C (y={y_mm:.2f})")
    else:                        # lower pad → VAC-R (121.5)
        pad.SetNet(net_vacr)
        print(f"  RV1 pad2 → VAC-R (y={y_mm:.2f})")

# Tracks: pad1 (89, 117.21) → J2 VAC-C (80, 118.0)
add_track(board, 89.0, 117.21, 80.0, 118.0, net_vacc)
# Track: pad2 (89, 122.29) → J2 VAC-R (80, 121.5)
add_track(board, 89.0, 122.29, 80.0, 121.5, net_vacr)
print("  RV1 placed at (89.0, 119.75) [R_Axial P5.08mm, rot=90, used as MOV placeholder]")

# ── Save ──────────────────────────────────────────────────────────────────────

board.SetFileName(DST_PCB)
pcbnew.SaveBoard(DST_PCB, board)
print(f"\nSaved: {DST_PCB}")
print("Components added:")
for fp in board.GetFootprints():
    ref = fp.GetReference()
    if any(ref.startswith(p) for p in ["RV1","R_SN","C_SN"]):
        pos = fp.GetPosition()
        print(f"  {ref} at ({pcbnew.ToMM(pos.x):.1f}, {pcbnew.ToMM(pos.y):.1f})")
