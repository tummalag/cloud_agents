# Desk Bot — 3D-printable figurine

A desk-sized robot you can print in PLA on a typical FDM machine. The repo
did not previously ship STL assets, so this folder is the print layout:

| File | Purpose |
|------|---------|
| `desk-bot.stl` | Binary STL, millimetres, Z-up, soles on Z = 0 |
| `desk-bot-preview.png` | Front and 3/4 views for a visual check before slicing |

## Dimensions

- Bounding box: **56.0 × 40.0 × 99.4 mm**
- Footprint: 56 × 40 mm base plate
- Print orientation: standing on the feet, as exported

## Generate and verify

```bash
pip install -r scripts/requirements-print.txt
python3 scripts/generate_desk_bot.py
python3 scripts/verify_stl.py stl/desk-bot.stl
```

The generator writes the STL and the preview. The verifier checks that the
file is a binary STL, watertight, consistently wound, positive volume, and
sitting on Z = 0.

## Suggested slicer settings

- Material: PLA
- Layer height: 0.20 mm
- Nozzle: 0.4 mm
- Infill: 15–20%
- Supports: none if printed standing on the base
- Brim: optional, useful on a small bed contact

The model is one solid piece: head with visor and eyes, ear fins, antenna,
torso with a chest heart, arms, legs, and a flat base.
