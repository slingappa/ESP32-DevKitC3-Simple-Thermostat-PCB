#!/usr/bin/env python3
"""
make_v4.py — Generate v4 schematic from v3 adding MOV + RC snubbers.

New components:
  RV1       Device:Varistor  14D201K     — across VAC-R / VAC-C
  R_SN1-6   Device:R         100R        — snubber series resistors
  C_SN1-6   Device:C         100nF/100V  — snubber capacitors

Run from pcb/ directory:
  python3 make_v4.py

Requires KiCad 10 installed at /Applications/KiCad/KiCad.app
"""

import re, uuid as _uuid, subprocess, shutil, os, sys

PCB_DIR  = os.path.dirname(os.path.abspath(__file__))
SRC_SCH  = os.path.join(PCB_DIR, "ESP32-DevKitC3-Simple-Thermostat-PCB_v3.kicad_sch")
SRC_PRO  = os.path.join(PCB_DIR, "ESP32-DevKitC3-Simple-Thermostat-PCB_v3.kicad_pro")
DST_SCH  = os.path.join(PCB_DIR, "ESP32-DevKitC3-Simple-Thermostat-PCB_v4.kicad_sch")
DST_PRO  = os.path.join(PCB_DIR, "ESP32-DevKitC3-Simple-Thermostat-PCB_v4.kicad_pro")
KICAD_CLI = "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
SYM_LIB   = "/Applications/KiCad/KiCad.app/Contents/SharedSupport/symbols/Device.kicad_sym"


# ── helpers ──────────────────────────────────────────────────────────────────

def new_uuid():
    return str(_uuid.uuid4())

def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()

def extract_symbol(libtext, name):
    """String-aware paren-matched extraction of (symbol "name" ...) block."""
    needle = f'(symbol "{name}"'
    i = libtext.find(needle)
    if i < 0:
        raise ValueError(f"Symbol {name!r} not found in library")
    depth, j = 0, i
    while j < len(libtext):
        c = libtext[j]
        if c == '"':                       # skip quoted strings
            j += 1
            while j < len(libtext) and libtext[j] != '"':
                if libtext[j] == '\\':
                    j += 1
                j += 1
        elif c == '(':
            depth += 1
        elif c == ')':
            depth -= 1
            if depth == 0:
                return libtext[i:j + 1]
        j += 1
    raise ValueError("Unbalanced parens extracting " + name)

def reindent(block, extra_tabs=1):
    pad = "\t" * extra_tabs
    return "\n".join(pad + ln if ln else ln for ln in block.splitlines())

def make_lib_entry(libtext, lib_id):
    """Return ready-to-embed lib_symbols block for lib_id like 'Device:Varistor'."""
    _, sym_name = lib_id.split(":", 1)
    block = extract_symbol(libtext, sym_name)
    block = block.replace(f'(symbol "{sym_name}"', f'(symbol "{lib_id}"', 1)
    return reindent(block, 1)   # lib: 1-tab depth → sch lib_symbols: 2-tab depth

def inject_lib_symbols(sch, libtext, lib_ids):
    """Inject missing symbol definitions into lib_symbols section."""
    marker = "(lib_symbols\n"
    idx = sch.find(marker)
    if idx < 0:
        raise ValueError("No (lib_symbols) in schematic")
    insert_at = idx + len(marker)
    chunks = []
    for lib_id in lib_ids:
        if f'(symbol "{lib_id}"' in sch:
            print(f"  {lib_id}: already present, skipping")
            continue
        chunks.append(make_lib_entry(libtext, lib_id) + "\n")
        print(f"  {lib_id}: injected")
    return sch[:insert_at] + "".join(chunks) + sch[insert_at:]

def root_uuid_of(sch):
    m = re.search(r'^\t\(uuid "([0-9a-f-]+)"\)', sch, re.M)
    if not m:
        raise ValueError("No root uuid found")
    return m.group(1)

def prop(name, value, x, y, hidden=False):
    hide_line = "\n\t\t\t(hide yes)" if hidden else ""
    return f'''\t\t(property "{name}" "{value}"
\t\t\t(at {x} {y} 0){hide_line}
\t\t\t(show_name no)
\t\t\t(do_not_autoplace no)
\t\t\t(effects
\t\t\t\t(font
\t\t\t\t\t(size 1.27 1.27)
\t\t\t\t)
\t\t\t)
\t\t)'''

def place_symbol(lib_id, ref, value, x, y, root_uuid, pins, footprint="", rot=0):
    """Generate a placed symbol instance block (KiCad 10 exact format)."""
    pin_lines = "\n".join(
        f'\t\t(pin "{p}"\n\t\t\t(uuid "{new_uuid()}")\n\t\t)' for p in pins
    )
    props = "\n".join([
        prop("Reference", ref,       x, y - 3.81),
        prop("Value",     value,     x, y + 2.54),
        prop("Footprint", footprint, x, y, hidden=True),
        prop("Datasheet", "",        x, y, hidden=True),
    ])
    return f'''\t(symbol
\t\t(lib_id "{lib_id}")
\t\t(at {x} {y} {rot})
\t\t(unit 1)
\t\t(body_style 1)
\t\t(exclude_from_sim no)
\t\t(in_bom yes)
\t\t(on_board yes)
\t\t(in_pos_files yes)
\t\t(dnp no)
\t\t(fields_autoplaced yes)
\t\t(uuid "{new_uuid()}")
{props}
{pin_lines}
\t\t(instances
\t\t\t(project ""
\t\t\t\t(path "/{root_uuid}"
\t\t\t\t\t(reference "{ref}")
\t\t\t\t\t(unit 1)
\t\t\t\t)
\t\t\t)
\t\t)
\t)
'''

def net_label(text, x, y, shape="input", rot=0):
    """Global net label (KiCad 10 exact format)."""
    return f'''\t(global_label "{text}"
\t\t(shape {shape})
\t\t(at {x} {y} {rot})
\t\t(fields_autoplaced yes)
\t\t(effects
\t\t\t(font
\t\t\t\t(size 1.27 1.27)
\t\t\t)
\t\t\t(justify left)
\t\t)
\t\t(uuid "{new_uuid()}")
\t\t(property "Intersheetrefs" "${{INTERSHEET_REFS}}"
\t\t\t(at {x + 5.0} {y} 0)
\t\t\t(hide yes)
\t\t\t(show_name no)
\t\t\t(do_not_autoplace no)
\t\t\t(effects
\t\t\t\t(font
\t\t\t\t\t(size 1.27 1.27)
\t\t\t\t)
\t\t\t\t(justify left)
\t\t\t)
\t\t)
\t)
'''

def wire(x1, y1, x2, y2):
    return f'''\t(wire
\t\t(pts (xy {x1:.3f} {y1:.3f}) (xy {x2:.3f} {y2:.3f}))
\t\t(stroke (width 0) (type default))
\t\t(uuid "{new_uuid()}")
\t)
'''

def insert_before_final_paren(sch, text):
    i = sch.rstrip().rfind(")")
    return sch[:i] + text + sch[i:]


# ── main ─────────────────────────────────────────────────────────────────────

print("=== Generating v4 schematic ===\n")

# Step 1: copy + upgrade to KiCad 10 format
print("1. Copying v3 → v4 and upgrading to KiCad 10 format...")
shutil.copy(SRC_SCH, DST_SCH)
shutil.copy(SRC_PRO, DST_PRO)
r = subprocess.run([KICAD_CLI, "sch", "upgrade", "--force", DST_SCH],
                   capture_output=True, text=True)
if r.returncode != 0:
    print("Upgrade failed:", r.stderr); sys.exit(1)
print("   OK:", r.stdout.strip())

# Step 2: load files
sch = read(DST_SCH)
lib = read(SYM_LIB)
root = root_uuid_of(sch)
print(f"   Root UUID: {root}")

# Step 3: inject lib symbols
print("\n2. Injecting lib symbols...")
sch = inject_lib_symbols(sch, lib, ["Device:Varistor", "Device:R", "Device:C"])

# Step 4: place MOV + snubbers
print("\n3. Placing components...")
blocks = []

# ── MOV: RV1 across VAC-R / VAC-C ──────────────────────────────────────────
# rot=0: pin1 at (MOV_X, MOV_Y+3.81), pin2 at (MOV_X, MOV_Y-3.81)
# VAC-R label above (rot=90 = label points up, connection at label anchor)
# VAC-C label below (rot=270 = label points down, connection at label anchor)
MOV_X, MOV_Y = 135.0, 50.0
blocks.append(place_symbol(
    "Device:Varistor", "RV1", "14D201K", MOV_X, MOV_Y, root, ["1", "2"],
    footprint="Varistor:RV_Disc_D14mm_W3.4mm_P7.5mm"
))
# pin1 top = (MOV_X, MOV_Y+3.81) → wire up → VAC-R label
blocks.append(net_label("VAC-R", MOV_X, MOV_Y + 7.62, rot=90))
blocks.append(wire(MOV_X, MOV_Y + 3.81, MOV_X, MOV_Y + 7.62))
# pin2 bottom = (MOV_X, MOV_Y-3.81) → wire down → VAC-C label
blocks.append(net_label("VAC-C", MOV_X, MOV_Y - 7.62, rot=270))
blocks.append(wire(MOV_X, MOV_Y - 3.81, MOV_X, MOV_Y - 7.62))
print("   RV1 (MOV 14D201K): placed at ({},{})".format(MOV_X, MOV_Y))

# ── RC snubbers across each relay NO contact ────────────────────────────────
# Components placed rot=90 so pins extend left/right:
#   rot=90: pin1 at (x-3.81, y), pin2 at (x+3.81, y)
# Layout: [out_net]──(rx-3.81,sy) R (rx+3.81,sy)──(cx-3.81,sy) C (cx+3.81,sy)──[RLY-C]
RELAY_OUTPUTS = [
    ("HEAT_W_5",              "RLY-C"),
    ("COOL_Y_6",              "RLY-C"),
    ("FAN_G_4",               "RLY-C"),
    ("HEAT{slash}REV_W2_7",   "RLY-C"),
    ("COOL-STAGE2_Y2_39",     "RLY-C"),
    ("PUMP_40",               "RLY-C"),
]

BASE_X   = 300.0
BASE_Y   =  20.0
STEP_Y   =  15.0
PIN_STUB =   3.81   # pin offset from center for rot=90
GAP      =   2.54   # gap between R pin2 and C pin1
R_OFFSET =  10.16   # R center from BASE_X
C_OFFSET =  R_OFFSET + PIN_STUB + GAP + PIN_STUB  # = 10.16 + 3.81 + 2.54 + 3.81 = 20.32

for i, (out_net, com_net) in enumerate(RELAY_OUTPUTS):
    sy    = BASE_Y + i * STEP_Y
    r_ref = f"R_SN{i+1}"
    c_ref = f"C_SN{i+1}"
    rx    = BASE_X + R_OFFSET          # R center x
    cx    = BASE_X + C_OFFSET          # C center x

    # rot=90 places component horizontal; pin1 left, pin2 right
    blocks.append(place_symbol(
        "Device:R", r_ref, "100R", rx, sy, root, ["1", "2"],
        footprint="Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal",
        rot=90
    ))
    blocks.append(place_symbol(
        "Device:C", c_ref, "100nF/100V", cx, sy, root, ["1", "2"],
        footprint="Capacitor_THT:C_Disc_D5.0mm_W2.5mm_P2.50mm",
        rot=90
    ))

    # out_net label: rot=180 → connection at anchor, pointing left
    blocks.append(net_label(out_net, BASE_X, sy, rot=180))
    # wire: label anchor → R pin1 (left side of R)
    blocks.append(wire(BASE_X, sy, rx - PIN_STUB, sy))
    # wire: R pin2 → C pin1
    blocks.append(wire(rx + PIN_STUB, sy, cx - PIN_STUB, sy))
    # RLY-C label: rot=0 → connection at anchor, pointing right
    blocks.append(net_label(com_net, cx + PIN_STUB, sy, rot=0))

    print(f"   {r_ref}+{c_ref} ({out_net}→{com_net}): y={sy}")

# Step 5: inject all blocks before final paren
sch = insert_before_final_paren(sch, "\n" + "".join(blocks))

# Step 6: update revision + project name
sch = sch.replace('(rev "V3.0")', '(rev "V4.0")')
sch = sch.replace(
    "ESP32-DevKitC3-Simple-Thermostat-PCB_v3",
    "ESP32-DevKitC3-Simple-Thermostat-PCB_v4"
)

# Step 7: write
opens  = sch.count("(")
closes = sch.count(")")
if opens != closes:
    print(f"\nERROR: paren imbalance {opens} vs {closes}"); sys.exit(1)

with open(DST_SCH, "w", encoding="utf-8") as f:
    f.write(sch)
print(f"\n4. Written: {DST_SCH}")
print(f"   Paren balance: {opens}/{closes} ✓")

# Step 8: ERC
print("\n5. Running ERC...")
r = subprocess.run(
    [KICAD_CLI, "sch", "erc",
     "--output", os.path.join(PCB_DIR, "erc_v4.txt"), DST_SCH],
    capture_output=True, text=True
)
print("  ", r.stdout.strip() or r.stderr.strip())

print("\n=== Done ===")
print("New components: RV1 (MOV) + R_SN1-6 (100R) + C_SN1-6 (100nF) = 13 total")
print("Open in KiCad to place on PCB and update netlist.")
