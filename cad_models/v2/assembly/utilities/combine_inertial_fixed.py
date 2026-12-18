"""
FreeCAD macro: combine mass, COM and inertia tensor of rigidly-fastened parts
into ONE equivalent link. Run inside the ASSEMBLY file.

FIXES vs. combine_torso_inertial.py
-----------------------------------
1. shape.MatrixOfInertia is relative to each shape's OWN CENTER OF MASS
   (axes parallel to the global axes), not the origin. The old script
   treated it as about-origin and then subtracted M*r^2 again, which drives
   the diagonal negative. Now each part is shifted from ITS COM to the
   COMBINED COM:  I = sum_i [ I_i + m_i (|d_i|^2 * E - d_i d_i^T) ]
2. Mirrored shapes (negative determinant) can come back inside-out with
   negative volume / negated inertia. This is auto-detected and corrected
   (no MIRRORED_LABELS list needed) and reported in the log.
3. Prints per-part diagnostics and checks the final tensor is physical.
"""

import FreeCAD as App
import csv
import os

DEFAULT_DENSITY_KG_M3 = 1240.0  # generic PLA fallback

# EDIT: exact Labels of the parts to combine
PART_LABELS = [
    "Body",
    "Body001",
    "Body (Mirror #1)",
    "Body002",
]


def get_density(obj):
    try:
        val = float(obj.ShapeMaterial.getPhysicalValue("Density"))  # kg/mm^3
        if val == val and val > 0:
            return val * 1e9  # -> kg/m^3
    except Exception:
        pass
    return None


def mat3(m):
    return [[m.A11, m.A12, m.A13],
            [m.A12, m.A22, m.A23],
            [m.A13, m.A23, m.A33]]


def get_part_data(obj):
    """mass (kg), global COM (m), inertia about the part's OWN COM (kg*m^2)."""
    shape = obj.Shape
    if shape.ShapeType == "Compound":
        solids = shape.Solids
        if len(solids) != 1:
            raise ValueError(f"{obj.Label}: Compound with {len(solids)} solids - ambiguous.")
        shape = solids[0]

    density = get_density(obj)
    used_default = density is None
    if used_default:
        density = DEFAULT_DENSITY_KG_M3

    flipped = shape.Volume < 0  # inside-out (mirrored) solid
    mass = abs(shape.Volume) * 1e-9 * density

    c = shape.CenterOfMass  # mm, global frame
    com = App.Vector(c.x / 1000.0, c.y / 1000.0, c.z / 1000.0)

    # MatrixOfInertia: unit density, mm^5, about the shape's own COM.
    # physical = value * density[kg/m^3] * 1e-15
    scale = density * 1e-15
    I = [[v * scale for v in row] for row in mat3(shape.MatrixOfInertia)]

    # A real inertia tensor has positive trace. Negative => sign-flipped.
    if (I[0][0] + I[1][1] + I[2][2]) < 0:
        I = [[-v for v in row] for row in I]
        flipped = True

    return mass, com, I, used_default, flipped


def main():
    doc = App.ActiveDocument
    if doc is None:
        App.Console.PrintError("No active document open.\n")
        return

    parts = []
    for label in PART_LABELS:
        objs = doc.getObjectsByLabel(label)
        if not objs:
            App.Console.PrintError(f"Could not find part labeled '{label}' - skipping.\n")
            continue
        try:
            mass, com, I, used_default, flipped = get_part_data(objs[0])
        except ValueError as e:
            App.Console.PrintWarning(str(e) + "\n")
            continue
        notes = ""
        if used_default:
            notes += " (DEFAULT DENSITY - CHECK MATERIAL)"
        if flipped:
            notes += " (sign-flipped shape, auto-corrected)"
        App.Console.PrintMessage(
            f"{label}: mass={mass:.5f} kg, COM(m)=({com.x:.5f}, {com.y:.5f}, {com.z:.5f}), "
            f"Ixx/Iyy/Izz about own COM={I[0][0]:.3e}/{I[1][1]:.3e}/{I[2][2]:.3e}{notes}\n")
        parts.append((label, mass, com, I))

    total_mass = sum(p[1] for p in parts)
    if total_mass <= 0.0:
        App.Console.PrintError("No valid parts processed - check PART_LABELS.\n")
        return

    cx = sum(p[1] * p[2].x for p in parts) / total_mass
    cy = sum(p[1] * p[2].y for p in parts) / total_mass
    cz = sum(p[1] * p[2].z for p in parts) / total_mass

    # Parallel-axis: move each part's tensor from its COM to the combined COM
    I_tot = [[0.0] * 3 for _ in range(3)]
    for _, m, com, I in parts:
        d = (com.x - cx, com.y - cy, com.z - cz)
        d2 = d[0] ** 2 + d[1] ** 2 + d[2] ** 2
        for i in range(3):
            for j in range(3):
                I_tot[i][j] += I[i][j] + m * ((d2 if i == j else 0.0) - d[i] * d[j])

    App.Console.PrintMessage("\n--- COMBINED LINK ---\n")
    App.Console.PrintMessage(f"Parts: {', '.join(p[0] for p in parts)}\n")
    App.Console.PrintMessage(f"Total mass (kg): {total_mass:.6f}\n")
    App.Console.PrintMessage(f"Combined COM (m, global): ({cx:.6f}, {cy:.6f}, {cz:.6f})\n")
    App.Console.PrintMessage("Inertia about combined COM (kg*m^2), global axes:\n")
    for row in I_tot:
        App.Console.PrintMessage("  " + "  ".join(f"{v: .8e}" for v in row) + "\n")

    # Sanity: diagonals positive and triangle inequality
    a, b, c = I_tot[0][0], I_tot[1][1], I_tot[2][2]
    if min(a, b, c) <= 0 or a + b < c or a + c < b or b + c < a:
        App.Console.PrintError("WARNING: tensor is not physically valid - check parts/density.\n")
    else:
        App.Console.PrintMessage("Sanity check passed (positive diag, triangle inequality).\n")

    out_dir = os.path.dirname(doc.FileName) if doc.FileName else os.path.expanduser("~")
    out_path = os.path.join(out_dir, f"{doc.Name}_combined_fixed.csv")
    with open(out_path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["mass_kg", "com_x_m", "com_y_m", "com_z_m",
                    "ixx", "iyy", "izz", "ixy", "ixz", "iyz"])
        w.writerow([total_mass, cx, cy, cz,
                    I_tot[0][0], I_tot[1][1], I_tot[2][2],
                    I_tot[0][1], I_tot[0][2], I_tot[1][2]])
    App.Console.PrintMessage(f"\nWrote {out_path}\n")


if __name__ == "__main__":
    main()
