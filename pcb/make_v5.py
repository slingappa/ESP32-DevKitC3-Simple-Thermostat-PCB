#!/usr/bin/env python3
"""
make_v5.py — Generate v5 schematic from v4.

Change vs v4:
  DS2  ILI9341_3p2_320x240  →  ILI9488_3p5_320x480  (primary display, populated)
  DS3  ILI9341_2p8_240x320  →  removed (obsolete alternate)
  DS1  ST7796S_4in_SPI_Touch unchanged (unpopulated alternate)

ILI9488 3.5" IPS module has identical 14-pin pinout to ST7796S 4" and ILI9341:
  Pin 1  VCC       Pin 8  LED
  Pin 2  GND       Pin 9  SDO(MISO)
  Pin 3  CS        Pin 10 T_CLK
  Pin 4  RESET     Pin 11 T_CS
  Pin 5  DC        Pin 12 T_DIN
  Pin 6  SDI(MOSI) Pin 13 T_DO
  Pin 7  SCK       Pin 14 T_IRQ

Firmware: already supports ILI9488 via auto-detection (DISPLAY_ILI9488 enum, dispW/dispH
scaling, touch cal branches). No firmware change needed — plug in the 3.5" IPS module.

Run from pcb/ directory:
  python3 make_v5.py

Requires KiCad 10 at /Applications/KiCad/KiCad.app
"""

import re, uuid as _uuid, subprocess, shutil, os, sys

PCB_DIR   = os.path.dirname(os.path.abspath(__file__))
SRC_SCH   = os.path.join(PCB_DIR, "ESP32-DevKitC3-Simple-Thermostat-PCB_v4.kicad_sch")
SRC_PRO   = os.path.join(PCB_DIR, "ESP32-DevKitC3-Simple-Thermostat-PCB_v4.kicad_pro")
DST_SCH   = os.path.join(PCB_DIR, "ESP32-DevKitC3-Simple-Thermostat-PCB_v5.kicad_sch")
DST_PRO   = os.path.join(PCB_DIR, "ESP32-DevKitC3-Simple-Thermostat-PCB_v5.kicad_pro")
DST_PRL   = os.path.join(PCB_DIR, "ESP32-DevKitC3-Simple-Thermostat-PCB_v5.kicad_prl")
SRC_PRL   = os.path.join(PCB_DIR, "ESP32-DevKitC3-Simple-Thermostat-PCB_v4.kicad_prl")
KICAD_CLI = "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"


def new_uuid():
    return str(_uuid.uuid4())


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def extract_block(text, start_needle):
    """String-aware paren-matched extraction from start_needle."""
    i = text.find(start_needle)
    if i < 0:
        return None, -1, -1
    depth, j = 0, i
    while j < len(text):
        c = text[j]
        if c == '"':
            j += 1
            while j < len(text) and text[j] != '"':
                if text[j] == '\\':
                    j += 1
                j += 1
        elif c == '(':
            depth += 1
        elif c == ')':
            depth -= 1
            if depth == 0:
                return text[i:j + 1], i, j + 1
        j += 1
    return None, -1, -1


def root_uuid_of(sch):
    m = re.search(r'^\t\(uuid "([0-9a-f-]+)"\)', sch, re.M)
    if not m:
        raise ValueError("No root uuid found")
    return m.group(1)


# ── ILI9488 lib symbol definition ────────────────────────────────────────────
# Identical pinout to ST7796S — just rename and update metadata.
# Footprint reuses the same 14-pin 2.54mm SPI module footprint.
ILI9488_LIB_SYMBOL = '''\t\t(symbol "ILI9488_3p5_320x480:ILI9488_3p5_320x480"
\t\t\t(pin_names
\t\t\t\t(offset 1.016)
\t\t\t)
\t\t\t(exclude_from_sim no)
\t\t\t(in_bom yes)
\t\t\t(on_board yes)
\t\t\t(property "Reference" "DS"
\t\t\t\t(at 0 17.78 0)
\t\t\t\t(effects
\t\t\t\t\t(font
\t\t\t\t\t\t(size 1.27 1.27)
\t\t\t\t\t)
\t\t\t\t)
\t\t\t)
\t\t\t(property "Value" "ILI9488_3p5_320x480"
\t\t\t\t(at 0 -17.78 0)
\t\t\t\t(effects
\t\t\t\t\t(font
\t\t\t\t\t\t(size 1.27 1.27)
\t\t\t\t\t)
\t\t\t\t)
\t\t\t)
\t\t\t(property "Footprint" "ST7796S_4in_Display:ST7796S_4in_SPI_Touch_Module_14P"
\t\t\t\t(at 0 -20.32 0)
\t\t\t\t(effects
\t\t\t\t\t(font
\t\t\t\t\t\t(size 1.27 1.27)
\t\t\t\t\t)
\t\t\t\t\t(hide yes)
\t\t\t\t)
\t\t\t)
\t\t\t(property "Datasheet" "https://www.lcdwiki.com/3.5inch_SPI_Module_ILI9488_SKU:MSP3520"
\t\t\t\t(at 0 -22.86 0)
\t\t\t\t(effects
\t\t\t\t\t(font
\t\t\t\t\t\t(size 1.27 1.27)
\t\t\t\t\t)
\t\t\t\t\t(hide yes)
\t\t\t\t)
\t\t\t)
\t\t\t(property "Description" "3.5 inch ILI9488 IPS SPI TFT LCD module 320x480 with XPT2046 touch, 14-pin 2.54mm header"
\t\t\t\t(at 0 -25.4 0)
\t\t\t\t(effects
\t\t\t\t\t(font
\t\t\t\t\t\t(size 1.27 1.27)
\t\t\t\t\t)
\t\t\t\t\t(hide yes)
\t\t\t\t)
\t\t\t)
\t\t\t(symbol "ILI9488_3p5_320x480_0_1"
\t\t\t\t(rectangle
\t\t\t\t\t(start -10.16 15.24)
\t\t\t\t\t(end 10.16 -15.24)
\t\t\t\t\t(stroke
\t\t\t\t\t\t(width 0.254)
\t\t\t\t\t\t(type default)
\t\t\t\t\t)
\t\t\t\t\t(fill
\t\t\t\t\t\t(type background)
\t\t\t\t\t)
\t\t\t\t)
\t\t\t)
\t\t\t(symbol "ILI9488_3p5_320x480_1_1"
\t\t\t\t(pin power_in line
\t\t\t\t\t(at -15.24 12.7 0)
\t\t\t\t\t(length 5.08)
\t\t\t\t\t(name "VCC"
\t\t\t\t\t\t(effects (font (size 1.27 1.27)))
\t\t\t\t\t)
\t\t\t\t\t(number "1"
\t\t\t\t\t\t(effects (font (size 1.27 1.27)))
\t\t\t\t\t)
\t\t\t\t)
\t\t\t\t(pin power_in line
\t\t\t\t\t(at -15.24 10.16 0)
\t\t\t\t\t(length 5.08)
\t\t\t\t\t(name "GND"
\t\t\t\t\t\t(effects (font (size 1.27 1.27)))
\t\t\t\t\t)
\t\t\t\t\t(number "2"
\t\t\t\t\t\t(effects (font (size 1.27 1.27)))
\t\t\t\t\t)
\t\t\t\t)
\t\t\t\t(pin input line
\t\t\t\t\t(at -15.24 6.35 0)
\t\t\t\t\t(length 5.08)
\t\t\t\t\t(name "CS"
\t\t\t\t\t\t(effects (font (size 1.27 1.27)))
\t\t\t\t\t)
\t\t\t\t\t(number "3"
\t\t\t\t\t\t(effects (font (size 1.27 1.27)))
\t\t\t\t\t)
\t\t\t\t)
\t\t\t\t(pin input line
\t\t\t\t\t(at -15.24 3.81 0)
\t\t\t\t\t(length 5.08)
\t\t\t\t\t(name "RESET"
\t\t\t\t\t\t(effects (font (size 1.27 1.27)))
\t\t\t\t\t)
\t\t\t\t\t(number "4"
\t\t\t\t\t\t(effects (font (size 1.27 1.27)))
\t\t\t\t\t)
\t\t\t\t)
\t\t\t\t(pin input line
\t\t\t\t\t(at -15.24 1.27 0)
\t\t\t\t\t(length 5.08)
\t\t\t\t\t(name "DC"
\t\t\t\t\t\t(effects (font (size 1.27 1.27)))
\t\t\t\t\t)
\t\t\t\t\t(number "5"
\t\t\t\t\t\t(effects (font (size 1.27 1.27)))
\t\t\t\t\t)
\t\t\t\t)
\t\t\t\t(pin input line
\t\t\t\t\t(at -15.24 -1.27 0)
\t\t\t\t\t(length 5.08)
\t\t\t\t\t(name "SDI(MOSI)"
\t\t\t\t\t\t(effects (font (size 1.27 1.27)))
\t\t\t\t\t)
\t\t\t\t\t(number "6"
\t\t\t\t\t\t(effects (font (size 1.27 1.27)))
\t\t\t\t\t)
\t\t\t\t)
\t\t\t\t(pin input line
\t\t\t\t\t(at -15.24 -3.81 0)
\t\t\t\t\t(length 5.08)
\t\t\t\t\t(name "SCK"
\t\t\t\t\t\t(effects (font (size 1.27 1.27)))
\t\t\t\t\t)
\t\t\t\t\t(number "7"
\t\t\t\t\t\t(effects (font (size 1.27 1.27)))
\t\t\t\t\t)
\t\t\t\t)
\t\t\t\t(pin input line
\t\t\t\t\t(at -15.24 -6.35 0)
\t\t\t\t\t(length 5.08)
\t\t\t\t\t(name "LED"
\t\t\t\t\t\t(effects (font (size 1.27 1.27)))
\t\t\t\t\t)
\t\t\t\t\t(number "8"
\t\t\t\t\t\t(effects (font (size 1.27 1.27)))
\t\t\t\t\t)
\t\t\t\t)
\t\t\t\t(pin output line
\t\t\t\t\t(at 15.24 8.89 180)
\t\t\t\t\t(length 5.08)
\t\t\t\t\t(name "SDO(MISO)"
\t\t\t\t\t\t(effects (font (size 1.27 1.27)))
\t\t\t\t\t)
\t\t\t\t\t(number "9"
\t\t\t\t\t\t(effects (font (size 1.27 1.27)))
\t\t\t\t\t)
\t\t\t\t)
\t\t\t\t(pin input line
\t\t\t\t\t(at 15.24 5.08 180)
\t\t\t\t\t(length 5.08)
\t\t\t\t\t(name "T_CLK"
\t\t\t\t\t\t(effects (font (size 1.27 1.27)))
\t\t\t\t\t)
\t\t\t\t\t(number "10"
\t\t\t\t\t\t(effects (font (size 1.27 1.27)))
\t\t\t\t\t)
\t\t\t\t)
\t\t\t\t(pin input line
\t\t\t\t\t(at 15.24 2.54 180)
\t\t\t\t\t(length 5.08)
\t\t\t\t\t(name "T_CS"
\t\t\t\t\t\t(effects (font (size 1.27 1.27)))
\t\t\t\t\t)
\t\t\t\t\t(number "11"
\t\t\t\t\t\t(effects (font (size 1.27 1.27)))
\t\t\t\t\t)
\t\t\t\t)
\t\t\t\t(pin input line
\t\t\t\t\t(at 15.24 0 180)
\t\t\t\t\t(length 5.08)
\t\t\t\t\t(name "T_DIN"
\t\t\t\t\t\t(effects (font (size 1.27 1.27)))
\t\t\t\t\t)
\t\t\t\t\t(number "12"
\t\t\t\t\t\t(effects (font (size 1.27 1.27)))
\t\t\t\t\t)
\t\t\t\t)
\t\t\t\t(pin output line
\t\t\t\t\t(at 15.24 -2.54 180)
\t\t\t\t\t(length 5.08)
\t\t\t\t\t(name "T_DO"
\t\t\t\t\t\t(effects (font (size 1.27 1.27)))
\t\t\t\t\t)
\t\t\t\t\t(number "13"
\t\t\t\t\t\t(effects (font (size 1.27 1.27)))
\t\t\t\t\t)
\t\t\t\t)
\t\t\t\t(pin output line
\t\t\t\t\t(at 15.24 -5.08 180)
\t\t\t\t\t(length 5.08)
\t\t\t\t\t(name "T_IRQ"
\t\t\t\t\t\t(effects (font (size 1.27 1.27)))
\t\t\t\t\t)
\t\t\t\t\t(number "14"
\t\t\t\t\t\t(effects (font (size 1.27 1.27)))
\t\t\t\t\t)
\t\t\t\t)
\t\t\t)
\t\t\t(embedded_fonts no)
\t\t)
'''


def inject_ili9488_lib_symbol(sch):
    """Add ILI9488 to lib_symbols if not present."""
    if 'ILI9488_3p5_320x480:ILI9488_3p5_320x480' in sch:
        print("  ILI9488 lib symbol: already present")
        return sch
    marker = "(lib_symbols\n"
    idx = sch.find(marker)
    if idx < 0:
        raise ValueError("No (lib_symbols) found")
    insert_at = idx + len(marker)
    print("  ILI9488 lib symbol: injected")
    return sch[:insert_at] + ILI9488_LIB_SYMBOL + sch[insert_at:]


def replace_ds2_symbol(sch, root_uuid):
    """Replace the DS2 ILI9341_3p2 placed instance with ILI9488_3p5."""
    # Find DS2 placed instance block
    ds2_block, i, j = extract_block(sch, '\t(symbol\n\t\t(lib_id "ILI9341_3p2_320x240:ILI9341_3p2_320x240")')
    if ds2_block is None:
        print("  DS2: not found as ILI9341_3p2 — may already be replaced")
        return sch

    # Extract current position of DS2
    at_match = re.search(r'\(at ([\d.-]+) ([\d.-]+) (\d+)\)', ds2_block)
    x = float(at_match.group(1)) if at_match else 165.1
    y = float(at_match.group(2)) if at_match else 34.29

    # Build replacement DS2 block as ILI9488
    pin_lines = "\n".join(
        f'\t\t(pin "{p}"\n\t\t\t(uuid "{new_uuid()}")\n\t\t)'
        for p in ["1","2","3","4","5","6","7","8","9","10","11","12","13","14"]
    )

    def prop(name, value, px, py, hidden=False):
        hide = "\n\t\t\t(hide yes)" if hidden else ""
        return (f'\t\t(property "{name}" "{value}"\n'
                f'\t\t\t(at {px} {py} 0){hide}\n'
                f'\t\t\t(show_name no)\n'
                f'\t\t\t(do_not_autoplace no)\n'
                f'\t\t\t(effects\n'
                f'\t\t\t\t(font\n'
                f'\t\t\t\t\t(size 1.27 1.27)\n'
                f'\t\t\t\t)\n'
                f'\t\t\t)\n'
                f'\t\t)')

    new_block = (
        f'\t(symbol\n'
        f'\t\t(lib_id "ILI9488_3p5_320x480:ILI9488_3p5_320x480")\n'
        f'\t\t(at {x} {y} 0)\n'
        f'\t\t(unit 1)\n'
        f'\t\t(body_style 1)\n'
        f'\t\t(exclude_from_sim no)\n'
        f'\t\t(in_bom yes)\n'
        f'\t\t(on_board yes)\n'
        f'\t\t(in_pos_files yes)\n'
        f'\t\t(dnp no)\n'
        f'\t\t(fields_autoplaced yes)\n'
        f'\t\t(uuid "{new_uuid()}")\n'
        + prop("Reference", "DS2", x, y - 20.32) + "\n"
        + prop("Value", "ILI9488_3p5_320x480", x, y - 17.78) + "\n"
        + prop("Footprint", "ST7796S_4in_Display:ST7796S_4in_SPI_Touch_Module_14P", x, y, hidden=True) + "\n"
        + prop("Datasheet", "https://www.lcdwiki.com/3.5inch_SPI_Module_ILI9488_SKU:MSP3520", x, y, hidden=True) + "\n"
        + prop("Description", "3.5 inch ILI9488 IPS SPI 320x480 + XPT2046 touch 14-pin", x, y, hidden=True) + "\n"
        + pin_lines + "\n"
        f'\t\t(instances\n'
        f'\t\t\t(project ""\n'
        f'\t\t\t\t(path "/{root_uuid}"\n'
        f'\t\t\t\t\t(reference "DS2")\n'
        f'\t\t\t\t\t(unit 1)\n'
        f'\t\t\t\t)\n'
        f'\t\t\t)\n'
        f'\t\t)\n'
        f'\t)\n'
    )

    print(f"  DS2: replaced ILI9341_3p2 → ILI9488_3p5 at ({x}, {y})")
    return sch[:i] + new_block + sch[j:]


def remove_ds3(sch):
    """Remove DS3 (ILI9341_2p8) placed instance — obsolete alternate."""
    ds3_block, i, j = extract_block(sch, '\t(symbol\n\t\t(lib_id "ILI9341_2p8_240x320:ILI9341_2p8_240x320")')
    if ds3_block is None:
        print("  DS3: not found (already removed or renamed)")
        return sch
    print("  DS3: removed (ILI9341_2p8 obsolete alternate)")
    # Also remove trailing newline after the block
    end = j
    if end < len(sch) and sch[end] == '\n':
        end += 1
    return sch[:i] + sch[end:]


def remove_ili9341_lib_symbols(sch):
    """Remove ILI9341_3p2 and ILI9341_2p8 from lib_symbols (no longer used)."""
    for lib_id in ["ILI9341_3p2_320x240:ILI9341_3p2_320x240",
                   "ILI9341_2p8_240x320:ILI9341_2p8_240x320"]:
        needle = f'(symbol "{lib_id}"'
        block, i, j = extract_block(sch, needle)
        if block is None:
            print(f"  lib_symbol {lib_id}: not found")
            continue
        end = j
        if end < len(sch) and sch[end] == '\n':
            end += 1
        sch = sch[:i] + sch[end:]
        print(f"  lib_symbol {lib_id}: removed")
    return sch


# ── main ─────────────────────────────────────────────────────────────────────

print("=== Generating v5 schematic ===\n")

# Step 1: copy v4 → v5
print("1. Copying v4 → v5...")
shutil.copy(SRC_SCH, DST_SCH)
shutil.copy(SRC_PRO, DST_PRO)
if os.path.exists(SRC_PRL):
    shutil.copy(SRC_PRL, DST_PRL)

# Upgrade to KiCad 10 format (v4 already upgraded, but re-run is idempotent)
r = subprocess.run([KICAD_CLI, "sch", "upgrade", "--force", DST_SCH],
                   capture_output=True, text=True)
if r.returncode != 0:
    print("Upgrade failed:", r.stderr); sys.exit(1)
print("   OK:", r.stdout.strip())

# Step 2: load
sch = read(DST_SCH)
root = root_uuid_of(sch)
print(f"   Root UUID: {root}")

# Step 3: inject ILI9488 lib symbol
print("\n2. Updating lib_symbols...")
sch = inject_ili9488_lib_symbol(sch)
sch = remove_ili9341_lib_symbols(sch)

# Step 4: replace DS2, remove DS3
print("\n3. Updating display symbols...")
sch = replace_ds2_symbol(sch, root)
sch = remove_ds3(sch)

# Step 5: update rev + project name
print("\n4. Updating revision...")
sch = sch.replace('(rev "V4.0")', '(rev "V5.0")')
sch = sch.replace(
    "ESP32-DevKitC3-Simple-Thermostat-PCB_v4",
    "ESP32-DevKitC3-Simple-Thermostat-PCB_v5"
)

# Step 6: paren check + write
opens  = sch.count("(")
closes = sch.count(")")
if opens != closes:
    print(f"\nERROR: paren imbalance {opens} vs {closes}"); sys.exit(1)

with open(DST_SCH, "w", encoding="utf-8") as f:
    f.write(sch)
print(f"\n5. Written: {DST_SCH}")
print(f"   Paren balance: {opens}/{closes} ✓")

# Step 7: ERC
print("\n6. Running ERC...")
r = subprocess.run(
    [KICAD_CLI, "sch", "erc",
     "--output", os.path.join(PCB_DIR, "erc_v5.txt"), DST_SCH],
    capture_output=True, text=True
)
print("  ", r.stdout.strip() or r.stderr.strip())

print("\n=== Done ===")
print("DS2: ILI9341_3p2 (320x240) → ILI9488_3p5 (320x480 IPS)")
print("DS3: ILI9341_2p8 removed")
print("Firmware: no change needed — auto-detects ILI9488 at boot")
