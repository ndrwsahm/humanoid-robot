"""
FreeCAD macro: combine mass, center of mass, and inertia tensor of several
rigidly-fastened parts (e.g. your 4 torso pieces) into ONE equivalent link,
using each part's actual Placement in the assembly.

RUN THIS INSIDE YOUR ASSEMBLY FILE (not the individual part files) - it
reads each part's Shape AS PLACED in the assembly, so positions/rotations
are already accounted for.

USAGE:
1. Open your assembly file (the one with all 4 torso pieces placed together).
2. Edit PART_LABELS below to match the exact Labels of your 4 pieces as
   shown in the tree.
3. Run as a macro (same steps as before: Macro -> Macros -> Create/Edit,
   paste this in, Execute).
4. Check the Report view for the combined mass/COM/inertia, and the CSV
   written next to your assembly file.

OUTPUT:
- Combined mass (kg)
- Combined center of mass, in the assembly's global frame (m)
- Combined inertia tensor, about the COMBINED COM, expressed in the
  assembly's global orientation (kg*m^2)

This combined inertia is what goes in the <inertial> block of the single
torso link in your URDF. The <origin> of that block should be the combined
COM position relative to wherever you define the link's own frame origin
(commonly a joint attachment point) - you'll need to offset by that
difference separately if the link frame isn't the assembly global origin.
"""

import FreeCAD as App
import csv
import os

DEFAULT_DENSITY_KG_M3 = 1240.0  # generic PLA fallback

# EDIT THIS: exact Labels of the parts to combine, as shown in the tree
PART_LABELS = [
    "FrontPlate",
    "BackPlate",
    "LeftPlate",
    "RightPlate",
]

# EDIT THIS: labels (from PART_LABELS above) that are mirrored copies.
# FreeCAD/OCC can return a sign-flipped inertia matrix for mirrored
# shapes (mass/COM are unaffected, only inertia) - list them here so
# the script corrects for it.
MIRRORED_LABELS = [
    # "Body (Mirror #1)",
]


def get_density(obj):
    try:
        mat = obj.ShapeMaterial
        val = mat.getPhysicalValue("Density")
        density_kg_mm3 = float(val)
        if density_kg_mm3 == density_kg_mm3:  # NaN check
            return density_kg_mm3 * 1e9  # kg/mm^3 -> kg/m^3
    except Exception:
        pass
    return None


def get_part_data(obj, is_mirrored=False):
    """Mass, global COM, and inertia-about-global-origin for one placed part."""
    shape = obj.Shape
    if shape.ShapeType == "Compound":
        solids = shape.Solids
        if len(solids) == 1:
            shape = solids[0]
        else:
            raise ValueError(f"{obj.Label}: Compound with {len(solids)} solids - ambiguous, skipping.")
    volume_m3 = shape.Volume * 1e-9
    density = get_density(obj)
    used_default = density is None
    if used_default:
        density = DEFAULT_DENSITY_KG_M3
    mass = volume_m3 * density

    com = shape.CenterOfMass  # mm, ALREADY in assembly global frame (placed)
    com_m = App.Vector(com.x / 1000.0, com.y / 1000.0, com.z / 1000.0)

    # MatrixOfInertia assumes unit density, giving raw values in mm^5.
    # Convert to physical inertia: multiply by density in kg/mm^3
    # (density_kg_m3 * 1e-9), then convert mm^2 -> m^2 (* 1e-6).
    # Combined: scale = density_kg_m3 * 1e-15
    m = shape.MatrixOfInertia
    scale = density * 1e-15
    sign = -1.0 if is_mirrored else 1.0
    I = [
        [sign * m.A11 * scale, sign * m.A12 * scale, sign * m.A13 * scale],
        [sign * m.A12 * scale, sign * m.A22 * scale, sign * m.A23 * scale],
        [sign * m.A13 * scale, sign * m.A23 * scale, sign * m.A33 * scale],
    ]

    return mass, com_m, I, used_default


def add_matrices(A, B):
    return [[A[i][j] + B[i][j] for j in range(3)] for i in range(3)]


def parallel_axis_shift(I_about_origin, total_mass, com):
    """
    Shift an inertia tensor from the global origin to the combined COM.
    I_about_com = I_about_origin - m * (|r|^2 * Identity - r (x) r)
    where r is the COM vector from the origin.
    """
    rx, ry, rz = com.x, com.y, com.z
    r2 = rx * rx + ry * ry + rz * rz
    outer = [
        [rx * rx, rx * ry, rx * rz],
        [rx * ry, ry * ry, ry * rz],
        [rx * rz, ry * rz, rz * rz],
    ]
    shift = [
        [total_mass * (r2 if i == j else 0) - total_mass * outer[i][j]
         for j in range(3)]
        for i in range(3)
    ]
    return add_matrices(I_about_origin, [[-x for x in row] for row in shift])


def main():
    doc = App.ActiveDocument
    if doc is None:
        App.Console.PrintError("No active document open.\n")
        return

    total_mass = 0.0
    weighted_com = App.Vector(0, 0, 0)
    I_origin_total = [[0, 0, 0], [0, 0, 0], [0, 0, 0]]
    found = []

    for label in PART_LABELS:
        objs = doc.getObjectsByLabel(label)
        if not objs:
            App.Console.PrintError(f"Could not find part labeled '{label}' - skipping.\n")
            continue
        obj = objs[0]
        try:
            mass, com, I, used_default = get_part_data(obj, is_mirrored=(label in MIRRORED_LABELS))
        except ValueError as e:
            App.Console.PrintWarning(str(e) + "\n")
            continue
        flag = " (DEFAULT DENSITY - CHECK MATERIAL)" if used_default else ""
        App.Console.PrintMessage(f"{label}: mass={mass:.4f} kg, COM={com}{flag}\n")

        total_mass += mass
        weighted_com = weighted_com + com * mass
        I_origin_total = add_matrices(I_origin_total, I)
        found.append(label)

    if total_mass == 0.0:
        App.Console.PrintError("No valid parts processed - check PART_LABELS.\n")
        return

    combined_com = weighted_com * (1.0 / total_mass)
    I_combined = parallel_axis_shift(I_origin_total, total_mass, combined_com)

    App.Console.PrintMessage("\n--- COMBINED TORSO LINK ---\n")
    App.Console.PrintMessage(f"Parts combined: {', '.join(found)}\n")
    App.Console.PrintMessage(f"Total mass (kg): {total_mass:.6f}\n")
    App.Console.PrintMessage(f"Combined COM (m, global frame): {combined_com}\n")
    App.Console.PrintMessage("Inertia about combined COM (kg*m^2):\n")
    for row in I_combined:
        App.Console.PrintMessage("  " + "  ".join(f"{v:.8f}" for v in row) + "\n")

    # Write CSV next to the assembly file
    out_dir = os.path.dirname(doc.FileName) if doc.FileName else os.path.expanduser("~")
    out_path = os.path.join(out_dir, f"{doc.Name}_combined_torso.csv")
    with open(out_path, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["mass_kg", "com_x_m", "com_y_m", "com_z_m",
                          "ixx", "iyy", "izz", "ixy", "ixz", "iyz"])
        writer.writerow([
            total_mass, combined_com.x, combined_com.y, combined_com.z,
            I_combined[0][0], I_combined[1][1], I_combined[2][2],
            I_combined[0][1], I_combined[0][2], I_combined[1][2],
        ])
    App.Console.PrintMessage(f"\nWrote combined result to {out_path}\n")


if __name__ == "__main__":
    main()
