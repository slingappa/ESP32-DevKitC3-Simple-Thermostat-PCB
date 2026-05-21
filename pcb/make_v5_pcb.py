#!/usr/bin/env python3
"""
make_v5_pcb.py — Add v5 PCB from v4, swapping display:
  DS2: ILI9341_3p2_320x240 → ILI9488_3p5_320x480
    - Keeps same footprint geometry (86x52mm body, header at local x=2, rot=0, B.Cu)
    - Replaces 3D model with ILI9488_3p5_Module.step
  DS3: ILI9341_2p8 → removed

Strategy: copy DS2 footprint block from v4, update value + 3D model path.
This preserves correct footprint geometry instead of cloning wrong DS1 (ST7796S 4in).

Run with KiCad's Python:
  /Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3.9 make_v5_pcb.py
"""

import sys, os, shutil, re, uuid as uuid_mod
sys.path.insert(0, "/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/lib/python3.9/site-packages")
import pcbnew

PCB_DIR = os.path.dirname(os.path.abspath(__file__))
SRC_PCB  = os.path.join(PCB_DIR, "ESP32-DevKitC3-Simple-Thermostat-PCB_v4.kicad_pcb")
DST_PCB  = os.path.join(PCB_DIR, "ESP32-DevKitC3-Simple-Thermostat-PCB_v5.kicad_pcb")
STEP_MODEL = os.path.join(PCB_DIR, "ILI9488_3p5_Module.step")

# ── Work directly on the S-expression text (footprint swap) ──────────────────
print("Loading v4 PCB text...")
shutil.copy(SRC_PCB, DST_PCB)

with open(DST_PCB) as f:
    content = f.read()

def extract_fp_block(text, ref):
    """Extract full footprint S-expr block for given reference."""
    idx = text.find(f'"{ref}"')
    if idx < 0:
        return None, -1, -1
    start = text.rfind('(footprint', 0, idx)
    depth = 0
    i = start
    while i < len(text):
        if text[i] == '(':  depth += 1
        elif text[i] == ')':
            depth -= 1
            if depth == 0:
                return text[start:i+1], start, i+1
        i += 1
    return None, -1, -1

# ── Remove DS3 ────────────────────────────────────────────────────────────────
ds3_block, s3, e3 = extract_fp_block(content, "DS3")
if ds3_block:
    content = content[:s3] + content[e3:]
    print("  Removed DS3")
else:
    print("  DS3 not found (already removed?)")

# ── Replace DS2: copy from v4, update value + uuid + 3D model ─────────────────
with open(SRC_PCB) as f:
    v4_content = f.read()

ds2_v4, _, _ = extract_fp_block(v4_content, "DS2")
if not ds2_v4:
    raise ValueError("DS2 not found in v4 PCB")

# Fresh UUID for footprint instance
ds2_new = re.sub(
    r'\(uuid "[0-9a-f-]+"\)',
    f'(uuid "{uuid_mod.uuid4()}")',
    ds2_v4,
    count=1
)

# Update value to ILI9488
ds2_new = ds2_new.replace('"ILI9341_3p2_320x240"', '"ILI9488_3p5_320x480"')

# Replace 3D model path (keep same offset/rotate — same physical form factor)
ds2_new = re.sub(
    r'"/home/jonnt/[^"]*ILI9341[^"]*\.step"',
    f'"{STEP_MODEL}"',
    ds2_new
)

# Replace DS2 in destination PCB
ds2_old, s2, e2 = extract_fp_block(content, "DS2")
if not ds2_old:
    raise ValueError("DS2 not found in destination PCB")

content = content[:s2] + ds2_new + content[e2:]
print(f"  Replaced DS2: ILI9341_3p2 → ILI9488_3p5")

# ── Save ──────────────────────────────────────────────────────────────────────
with open(DST_PCB, 'w') as f:
    f.write(content)
print(f"\nSaved: {DST_PCB}")
print("Verify DS references:")
for ref in ["DS1", "DS2", "DS3"]:
    present = f'"{ref}"' in content
    print(f"  {ref}: {'present' if present else 'absent'}")
print(f"ILI9488 model attached: {STEP_MODEL in content}")
