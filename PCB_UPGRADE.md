# PCB Upgrade Session Reference

## v5 — ILI9488 3.5" IPS Display Upgrade

**Goal:** Swap DS2 display from ILI9341 3.2" TN → ILI9488 3.5" IPS (same 14-pin SPI+XPT2046 interface, drop-in).  
**Result:** `pcb/make_v5.py` + `pcb/make_v5_pcb.py` generate v5 schematic + PCB. 8 renders in `renders/`. Branch: `pcb/v4-mov-snubbers`.

### What Changed (v4 → v5)

| Change | Detail |
|---|---|
| DS2 symbol | ILI9341_3p2_320x240 → ILI9488_3p5_320x480 (new lib symbol injected) |
| DS3 removed | ILI9341_2p8 unpopulated alternate — removed from schematic |
| DS2 PCB footprint | Cloned from DS1 initially (bug) → fixed to reuse ILI9341_3p2 footprint geometry from v4 |
| DS2 3D model | Generated `ILI9488_3p5_Module.step` via CadQuery (86×55mm PCB + glass + 14-pin header) |
| Rev | V4.0 → V5.0 |

### How to Reproduce v5 Schematic

```bash
cd pcb/
python3 make_v5.py
# Output: ESP32-DevKitC3-Simple-Thermostat-PCB_v5.kicad_sch
```

### How to Reproduce v5 PCB

```bash
/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3.9 \
  pcb/make_v5_pcb.py
# Output: ESP32-DevKitC3-Simple-Thermostat-PCB_v5.kicad_pcb
```

### How to Reproduce v5 Renders

```bash
PCB=pcb/ESP32-DevKitC3-Simple-Thermostat-PCB_v5.kicad_pcb

# Bare board (strip 3D model block first for no-display renders)
kicad-cli pcb render --output renders/render_v5_top_flat.png    --side top    --zoom 1.1 $PCB
kicad-cli pcb render --output renders/render_v5_bottom_flat.png --side bottom --zoom 1.1 $PCB
kicad-cli pcb render --output renders/render_v5_top_iso.png     --side top    --rotate -25,0,30 --zoom 0.85 $PCB
kicad-cli pcb render --output renders/render_v5_bottom_iso.png  --side bottom --rotate  25,0,30 --zoom 0.85 $PCB
```

### Critical: DS2 Footprint Fix

**Bug:** `make_v5_pcb.py` originally cloned DS2 from DS1 (ST7796S 4in footprint, 108mm body). Wrong — display hung off board edge.

**Fix:** Copy DS2 footprint block from v4 (ILI9341_3p2, 86×52mm body, header at local x=2, rot=0, B.Cu). Update value + 3D model path only.

### 3D Model Alignment (ILI9488_3p5_Module.step)

STEP model: 86mm(x) × 55mm(y), origin at PCB center, header connector at x=−43.

For DS2 footprint (B.Cu, rot=0, at (108.5, 129.03)):
- Body local: x=3..86.3, y=−3..−52 → center (44.65, −27.5)
- Correct offset: `(45, -27.5, 8)`, rotate: `(0, 0, 0)`
- B.Cu coordinate rule: offset ox positive = moves model toward smaller board_x

**Lesson:** For B.Cu footprints, the 3D offset is in **mirrored** local space. Empirically: ox=45 aligns model x-center at footprint body center. Do NOT use rot_z=90 (makes display portrait instead of landscape).

### Connector Silkscreen Labels (post-v5 session)

Pin labels added to all connectors for assembly/debug clarity:

| Connector | Pins | Layer |
|---|---|---|
| J3 (DS18B20) | DATA / 3V3 / GND | F.SilkS |
| J5 (I2C) | VCC / GND / SCL / SDA | B.SilkS (back-side component) |
| J7 (Power tap) | +5V / VCC / 3V3 | F.SilkS |

**Note:** J7 has no GND pin — useless as standalone power header. Fix pending (expand to 1x04 + add GND in schematic).

### Connector Reference

| Ref | Footprint | Purpose | Nets |
|---|---|---|---|
| J2 | Phoenix PT-1,5-9-3.5-H 9-pin | AC-in + relay outputs | VAC-R, VAC-C, HEAT, COOL, FAN, HEAT/REV, COOL-STAGE2, PUMP |
| J3 | PinHeader 1x03 | DS18B20 temp sensor | DATA, 3.3V, GND |
| J5 | PinSocket 1x04 (B.Cu) | I2C expansion | VCC, GND, SCL, SDA |
| J7 | PinHeader 1x03 | Power tap | +5V, VCC(raw), 3.3V |
| J1 | PinHeader 1x18 | Relay expansion header | 6× relay + 5V + GND per channel |

### 3D Models — Coverage

| Ref | Model | Status |
|---|---|---|
| DS2 | ILI9488_3p5_Module.step (CadQuery) | ✓ |
| DS1 | ST7796S 4in — no stock model | bare pads |
| U1 | ESP32-S3-DevKitC — no stock model | bare pads |
| D7 | KBP bridge — no matching stock model | bare pads |

### v5 Files

| File | Purpose |
|---|---|
| `pcb/make_v5.py` | Schematic generator — v4→v5, injects ILI9488 lib symbol, replaces DS2, removes DS3 |
| `pcb/make_v5_pcb.py` | PCB generator — copies v4, replaces DS2 with correct footprint + ILI9488 model |
| `pcb/ILI9488_3p5_Module.step` | CadQuery-generated STEP model for 3.5" display module |
| `pcb/ESP32-DevKitC3-Simple-Thermostat-PCB_v5.kicad_sch` | v5 schematic |
| `pcb/ESP32-DevKitC3-Simple-Thermostat-PCB_v5.kicad_pcb` | v5 PCB layout with connector pin labels |
| `renders/render_v5_*.png` | 8 renders: flat+iso × top/bottom × with/without display |

### Case Updates (v5 session)

Only `case/freecad_front_case.py` needed changes — display opening resized for ILI9488 3.5":

| Param | Old (ILI9341 3.2") | New (ILI9488 3.5") |
|---|---|---|
| `display_width` | 68.0mm | 79.0mm (full cover glass) |
| `display_height` | 50.0mm | 52.0mm |
| Center calculation | from `display_holes[]` array + fudge offsets | from DS2 module body center (87.15, 40.53) |

Back case: no changes needed.

Outputs regenerated with FreeCAD 1.1.1 (`freecadcmd case/freecad_front_case.py`):
- `case/freecad_outputs/front_case_display_freecad.step`
- `case/freecad_outputs/front_case_display_freecad.stl`
- `case/freecad_outputs/front_case_display_freecad.FCStd`

**Note:** `CE5_front_case_display_freecad.gcode` is stale — re-slice from updated STL.

**Regenerate case outputs:**
```bash
/Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd case/freecad_front_case.py
```

---

## v4 Upgrade — Session Reference

**Goal:** Add MOV + RC snubbers to ESP32-S3 thermostat schematic (PCB v3 → v4).  
**Result:** `pcb/make_v4.py` generates fully-netted v4 schematic. 0 new ERC errors. Branch: `pcb/v4-mov-snubbers`.

---

## What Was Added (v4 Components)

| Ref | Symbol | Value | Purpose |
|---|---|---|---|
| RV1 | Device:Varistor | 14D201K | MOV across VAC-R / VAC-C — inductive spike suppression |
| R_SN1–6 | Device:R | 100Ω 0.5W | RC snubber series resistor per relay NO contact |
| C_SN1–6 | Device:C | 100nF/100V | RC snubber cap per relay NO contact |

Snubber nets: HEAT_W_5, COOL_Y_6, FAN_G_4, HEAT/REV_W2_7, COOL-STAGE2_Y2_39, PUMP_40 → all connect through R→C → RLY-C.

---

## Environment

```
KiCad 10.0.x at /Applications/KiCad/KiCad.app
kicad-cli at /Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli
Device.kicad_sym at /Applications/KiCad/KiCad.app/Contents/SharedSupport/symbols/Device.kicad_sym
Source schematic: pcb/ESP32-DevKitC3-Simple-Thermostat-PCB_v3.kicad_sch (KiCad 9 format)
Output: pcb/ESP32-DevKitC3-Simple-Thermostat-PCB_v4.kicad_sch (KiCad 10 format)
```

---

## How to Reproduce v4 Schematic

```bash
cd pcb/
python3 make_v4.py
# Output: ESP32-DevKitC3-Simple-Thermostat-PCB_v4.kicad_sch
# ERC report: erc_v4.txt
```

## How to Reproduce v4 PCB Layout

```bash
# Requires KiCad 10's own Python (pcbnew module not in system Python)
/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3.9 \
  pcb/make_v4_pcb.py
# Output: ESP32-DevKitC3-Simple-Thermostat-PCB_v4.kicad_pcb
```

**pcbnew notes:**
- Import: `sys.path.insert(0, "/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/lib/python3.9/site-packages")`
- `assert "traits" failed` warning on stdout is harmless — pcbnew works fine headless
- `pcbnew.FootprintLoad(lib_path, fp_name)` — lib_path must be absolute `.pretty` dir
- Varistor disc footprints are **non-symmetric** (pad1 at origin, pad2 offset). Use axial R footprint as placeholder for MOV in vertical orientation.
- Footprint rotation 90°: pad1 moves to `(x, y - half_pitch)`, pad2 to `(x, y + half_pitch)`
- Net assignment: `pad.SetNet(net)` where net = `board.GetNetInfo().NetsByName()["NET_NAME"]`

## How to Reproduce 3D Renders

```bash
KICAD=/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli

# v3 renders (no new components)
PCB=pcb/ESP32-DevKitC3-Simple-Thermostat-PCB_v3.kicad_pcb
$KICAD pcb render --output pcb/render_top_iso.png   --width 1920 --height 1080 --quality high --rotate -30,0,30 --perspective --floor --background opaque $PCB
$KICAD pcb render --output pcb/render_top.png        --width 1920 --height 1080 --quality high --side top --background opaque $PCB
$KICAD pcb render --output pcb/render_front_iso.png  --width 1920 --height 1080 --quality high --rotate 30,0,-20 --perspective --floor --background opaque $PCB
$KICAD pcb render --output pcb/render_bottom.png     --width 1920 --height 1080 --quality high --side bottom --background opaque $PCB

# v4 renders (shows MOV + snubbers)
PCB=pcb/ESP32-DevKitC3-Simple-Thermostat-PCB_v4.kicad_pcb
$KICAD pcb render --output pcb/render_v4_top_iso.png   --width 1920 --height 1080 --quality high --rotate -30,0,30 --perspective --floor --background opaque $PCB
$KICAD pcb render --output pcb/render_v4_top.png        --width 1920 --height 1080 --quality high --side top --background opaque $PCB
$KICAD pcb render --output pcb/render_v4_front_iso.png  --width 1920 --height 1080 --quality high --rotate 30,0,-20 --perspective --floor --background opaque $PCB
$KICAD pcb render --output pcb/render_v4_bottom.png     --width 1920 --height 1080 --quality high --side bottom --background opaque $PCB
```

---

## Key KiCad 10 S-Expression Facts (Hard-Won)

### Format version
- v3 schematic is KiCad 9 format (`version 20250114`)
- **Must upgrade before modifying:** `kicad-cli sch upgrade --force <file.kicad_sch>`
- Upgraded format: `version 20260306`

### lib_symbols injection
- Find marker `(lib_symbols\n`, insert right after it
- Each injected symbol needs **2-tab indent** (library file uses 1-tab; add 1 extra)
- Rename symbol: replace `(symbol "Varistor"` → `(symbol "Device:Varistor"` (first occurrence only)
- Use **string-aware** paren extraction — skip chars inside `"..."` to avoid counting parens in quoted strings

### Placed symbol required fields (KiCad 10)
All of these are required or KiCad silently drops the symbol:
```
(body_style 1)
(in_pos_files yes)
(show_name no)        ← inside each property block
(do_not_autoplace no) ← inside each property block
```

### Global label format
- Property name is `"Intersheetrefs"` (NOT `"Intersheet References"` — wrong, ignored)
- Connection point = the `(at x y rot)` anchor coordinate

### Pin geometry (Device:R, Device:C, Device:Varistor)
From library: pin1 at `(0, +3.81)`, pin2 at `(0, -3.81)` in symbol space.

**KiCad flips Y** when placing into schematic space:
- `rot=0` placement at `(x, y)`: pin1 → `(x, y-3.81)`, pin2 → `(x, y+3.81)`
- `rot=90` placement at `(x, y)`: pin1 → `(x-3.81, y)`, pin2 → `(x+3.81, y)`

Verify actual pin positions using ERC output — it reports exact schematic coordinates.

### Wire connection rule
Wire endpoint must land **exactly** on pin coordinate. Off by even 0.01mm = unconnected.  
Use ERC `endpoint_off_grid` warnings to locate mismatches (3.81 is not on 2.54 grid — this is cosmetic, doesn't break connectivity).

### Verify connectivity
```bash
kicad-cli sch export netlist --format kicadxml --output /tmp/netlist.xml <file.kicad_sch>
python3 -c "
import xml.etree.ElementTree as ET
tree = ET.parse('/tmp/netlist.xml')
nets = tree.findall('.//net')
for net in nets:
    name = net.get('name')
    refs = [n.get('ref') for n in net.findall('node')]
    print(name, refs)
"
```

---

## Mistakes Made (Don't Repeat)

| Mistake | Symptom | Fix |
|---|---|---|
| Modifying KiCad 9 schematic directly | `kicad-cli` fails to load, or loads empty | Run `kicad-cli sch upgrade --force` first |
| Wrong injection point for lib_symbols | Symbols appear outside lib_symbols block, KiCad drops them | Use `(lib_symbols\n` marker, insert immediately after |
| Simple paren depth counting | `extract_symbol()` returns truncated block when symbol name appears in quoted strings | Skip characters inside `"..."` during depth count |
| Wrong indentation on injected symbols | KiCad ignores or mis-parses symbols | Library is 1-tab; schematic lib_symbols needs 2-tab; use `reindent(block, 1)` |
| Missing KiCad 10 fields in placed symbols | Symbols parse but show as empty/invalid in KiCad | Add `(body_style 1)`, `(in_pos_files yes)`, `(show_name no)`, `(do_not_autoplace no)` |
| Wrong global_label property name | Intersheetrefs not shown, ERC warns | Use `"Intersheetrefs"` not `"Intersheet References"` |
| rot=0 with horizontal wires | Pins extend up/down, wires miss them | Use `rot=90` for horizontal component orientation |
| Assumed pin1 = top of symbol | Wires connected to wrong pin endpoint | KiCad flips Y: pin1 (sym `+3.81`) → schematic `y-3.81`. Verify with ERC coordinates |

---

## ERC Baseline

| Metric | v3 | v4 |
|---|---|---|
| Errors | 81 | 81 (unchanged) |
| Warnings | 79 | 132 (+53) |
| New warnings | — | `endpoint_off_grid` (3.81 not on 2.54 grid), `lib_symbol_issues`, `footprint_link_issues` |

New warnings are cosmetic/expected — no new connectivity errors. All 13 new components correctly netted.

---

## Next Steps for v4 PCB Layout

1. Open `ESP32-DevKitC3-Simple-Thermostat-PCB_v4.kicad_sch` in KiCad
2. Run Tools → Update PCB from Schematic (imports 13 new footprints)
3. Place new components:
   - RV1 (MOV disc 14mm): near J2 VAC-R/VAC-C terminals
   - R_SN1-6 + C_SN1-6: near each relay NO pin (K1/K2/K3/K4/K5/K7)
4. Route new traces, re-run DRC
5. Export Gerbers → `jlcpcb/` directory (follow existing pattern)
6. Update BOM (`BOM-Digikey-2_board-order.xls`) with 3 new line items

---

## Files

| File | Purpose |
|---|---|
| `pcb/make_v4.py` | Schematic generator — produces v4 `.kicad_sch` from v3 |
| `pcb/make_v4_pcb.py` | PCB layout generator — places + routes 13 new footprints via pcbnew API |
| `pcb/ESP32-DevKitC3-Simple-Thermostat-PCB_v4.kicad_sch` | Generated v4 schematic |
| `pcb/ESP32-DevKitC3-Simple-Thermostat-PCB_v4.kicad_pro` | KiCad project file for v4 |
| `pcb/erc_v4.txt` | ERC report (213 violations: 81 errors all pre-existing, 132 warnings) |
| `pcb/render_top_iso.png` | v3 3D render — isometric top-left (no snubbers) |
| `pcb/render_top.png` | v3 3D render — straight down top |
| `pcb/render_front_iso.png` | v3 3D render — isometric front |
| `pcb/render_bottom.png` | v3 3D render — bottom copper |
| `pcb/render_v4_top_iso.png` | v4 3D render — isometric top-left (snubbers visible) |
| `pcb/render_v4_top.png` | v4 3D render — straight down top |
| `pcb/render_v4_front_iso.png` | v4 3D render — isometric front |
| `pcb/render_v4_bottom.png` | v4 3D render — bottom copper |
| `pcb/ESP32-DevKitC3-Simple-Thermostat-PCB_v4.kicad_pcb` | v4 PCB layout with all 13 components placed and routed |
| `docs/pcb_research/GAP_ANALYSIS.md` | Full gap analysis vs research specs |
| `docs/pcb_research/HONEYWELL_COMPARISON.md` | Side-by-side vs Honeywell T6/T9 |
