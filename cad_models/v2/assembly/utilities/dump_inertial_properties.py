"""
FreeCAD macro: dump mass, center of mass, and inertia tensor for every
solid object in the active document to a CSV file.

USAGE:
1. Open your FreeCAD document (all parts/links should be visible in the tree).
2. Make sure each part has the correct Material assigned (density used below
   falls back to a default if a part has no material set).
3. Macro menu -> Macros... -> Create new macro (or just paste into the
   Python console / run as a macro), then Execute.
4. Output CSV will be written next to your FreeCAD file (or to your home
   directory if the doc hasn't been saved yet).

OUTPUT COLUMNS:
  name, mass_kg, com_x_m, com_y_m, com_z_m,
  ixx, iyy, izz, ixy, ixz, iyz   (all in kg*m^2, about the part's LOCAL ORIGIN)

IMPORTANT:
- FreeCAD's MatrixOfInertia is computed about the object's local origin,
  NOT necessarily its center of mass. If your local origin != COM, apply
  the parallel axis theorem before using these in a URDF <inertial> block
  (URDF wants inertia about the link's COM, expressed in the link frame).
- Density is read from the object's assigned Material if available;
  otherwise DEFAULT_DENSITY_KG_M3 below is used. Edit as needed.
- Only objects with a valid .Shape.Volume > 0 are processed (skips
  sketches, bodies with no solid, groups, etc.)
"""

import FreeCAD as App
import csv
import os

DEFAULT_DENSITY_KG_M3 = 1240.0  # generic PLA, used if a part has no material set

def get_density(obj):
    """Try to pull density (kg/m^3) from the object's Material property."""
    try:
        mat = obj.ShapeMaterial
        val = mat.getPhysicalValue("Density")
        # val is a FreeCAD Quantity in kg/mm^3 - check it's a real number, not nan
        density_kg_mm3 = float(val)
        if density_kg_mm3 == density_kg_mm3:  # NaN check (NaN != NaN)
            return density_kg_mm3 * 1e9  # kg/mm^3 -> kg/m^3
    except Exception:
        pass

    return None


def process_document(doc):
    # Skip internal Part Design features (Pad, Pocket, Fillet, etc.) and
    # sketches/datums - we only want top-level solids: PartDesign Bodies,
    # or plain Part::Feature objects not living inside a Body.
    SKIP_PREFIXES = ("Sketcher::", "PartDesign::", "Part::Origin", "App::Origin")
    KEEP_TYPES = ("PartDesign::Body",)

    rows = []
    for obj in doc.Objects:
        if not hasattr(obj, "Shape"):
            continue
        type_id = obj.TypeId
        if type_id in KEEP_TYPES:
            pass  # a Body itself - always process
        elif type_id.startswith(SKIP_PREFIXES):
            continue  # internal feature, sketch, or datum - skip
        shape = obj.Shape
        try:
            if shape is None or shape.Volume <= 0:
                continue
        except RuntimeError:
            # shape is invalid (e.g. empty Body, Origin, Sketch) - skip it
            continue

        # Compounds (multi-solid groupings) don't expose CenterOfMass/
        # MatrixOfInertia directly - use the enclosed solid instead if
        # there's exactly one, otherwise skip (ambiguous which to use).
        if shape.ShapeType == "Compound":
            solids = shape.Solids
            if len(solids) == 1:
                shape = solids[0]
            else:
                App.Console.PrintWarning(
                    f"{obj.Label}: Compound with {len(solids)} solids - skipping (ambiguous).\n"
                )
                continue

        volume_m3 = shape.Volume * 1e-9  # mm^3 -> m^3
        density = get_density(obj)
        used_default = False
        if density is None:
            density = DEFAULT_DENSITY_KG_M3
            used_default = True

        mass = volume_m3 * density

        com = shape.CenterOfMass  # mm, local coordinate system
        com_m = (com.x / 1000.0, com.y / 1000.0, com.z / 1000.0)

        # MatrixOfInertia assumes unit density, giving raw values in mm^5.
        # Convert to physical inertia: multiply by density in kg/mm^3
        # (density_kg_m3 * 1e-9), then convert mm^2 -> m^2 (* 1e-6).
        # Combined: scale = density_kg_m3 * 1e-15
        m = shape.MatrixOfInertia
        scale = density * 1e-15
        ixx = m.A11 * scale
        iyy = m.A22 * scale
        izz = m.A33 * scale
        ixy = m.A12 * scale
        ixz = m.A13 * scale
        iyz = m.A23 * scale

        rows.append({
            "name": obj.Label,
            "mass_kg": mass,
            "density_used": density,
            "density_was_default": used_default,
            "com_x_m": com_m[0],
            "com_y_m": com_m[1],
            "com_z_m": com_m[2],
            "ixx": ixx,
            "iyy": iyy,
            "izz": izz,
            "ixy": ixy,
            "ixz": ixz,
            "iyz": iyz,
        })

    return rows


def main():
    doc = App.ActiveDocument
    if doc is None:
        App.Console.PrintError("No active document open.\n")
        return

    rows = process_document(doc)
    if not rows:
        App.Console.PrintWarning("No solid objects with volume found.\n")
        return

    # Figure out where to save
    if doc.FileName:
        out_dir = os.path.dirname(doc.FileName)
    else:
        out_dir = os.path.expanduser("~")
    out_path = os.path.join(out_dir, f"{doc.Name}_inertial_properties.csv")

    fieldnames = [
        "name", "mass_kg", "density_used", "density_was_default",
        "com_x_m", "com_y_m", "com_z_m",
        "ixx", "iyy", "izz", "ixy", "ixz", "iyz",
    ]
    with open(out_path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)

    App.Console.PrintMessage(f"Wrote {len(rows)} parts to {out_path}\n")
    for row in rows:
        flag = " (DEFAULT DENSITY - CHECK MATERIAL)" if row["density_was_default"] else ""
        App.Console.PrintMessage(
            f"  {row['name']}: mass={row['mass_kg']:.4f} kg{flag}\n"
        )


if __name__ == "__main__":
    main()
