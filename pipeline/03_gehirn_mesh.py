"""Schritt 3: Aus der SynthSeg-Segmentierung 3D-Oberflächen bauen (Maßstab 1:1 in mm).

Aufruf:  python pipeline/03_gehirn_mesh.py [daten/synthseg/seg.nii.gz]
Eingabe: SynthSeg-Labelbild (1 mm)
Ausgabe: viewer/brain.b64.txt, viewer/brain.json (für viewer/index.html)
         daten/export/gehirn_1zu1.stl (3D-Druck)
"""
import base64
import json
import os
import sys

import nibabel as nib
import numpy as np
import trimesh
from scipy import ndimage
from skimage import measure

SEG = sys.argv[1] if len(sys.argv) > 1 else "daten/synthseg/seg.nii.gz"
OUT = "viewer"
UP = 2  # Upsampling vor Marching Cubes -> glattere Oberfläche ohne Treppen

L_HEMI = [2, 3, 4, 5, 10, 11, 12, 13, 17, 18, 26, 28]
R_HEMI = [41, 42, 43, 44, 49, 50, 51, 52, 53, 54, 58, 60]
GROUPS = [
    # key, Name, Labels, Gruppe, Ziel-Dreiecke
    ("lh", "Linke Großhirnhälfte", L_HEMI, "cortex", 160000),
    ("rh", "Rechte Großhirnhälfte", R_HEMI, "cortex", 160000),
    ("lwm", "Weiße Substanz links", [2, 4, 5, 10, 11, 12, 13, 26, 28], "wm", 60000),
    ("rwm", "Weiße Substanz rechts", [41, 43, 44, 49, 50, 51, 52, 58, 60], "wm", 60000),
    ("cb", "Kleinhirn", [7, 8, 46, 47], "cerebellum", 70000),
    ("bs", "Hirnstamm", [16, 28, 60], "brainstem", 25000),
    ("vent", "Ventrikel", [4, 5, 14, 15, 43, 44], "ventricles", 30000),
    ("thal", "Thalamus", [10, 49], "deep", 12000),
    ("caud", "Nucleus caudatus", [11, 50], "deep", 12000),
    ("put", "Putamen", [12, 51], "deep", 12000),
    ("pall", "Globus pallidus", [13, 52], "deep", 6000),
    ("hip", "Hippocampus", [17, 53], "deep", 12000),
    ("amy", "Amygdala", [18, 54], "deep", 6000),
    ("acc", "Nucleus accumbens", [26, 58], "deep", 4000),
]


def surface(seg, labels, affine, target, mask=None, up=UP):
    if mask is None:
        mask = np.isin(seg, labels)
        mask = ndimage.binary_fill_holes(mask) if labels in (L_HEMI, R_HEMI) else mask
    if not mask.any():
        return None
    idx = np.argwhere(mask)
    lo = np.maximum(idx.min(0) - 3, 0)
    hi = np.minimum(idx.max(0) + 4, mask.shape)
    sub = mask[lo[0]:hi[0], lo[1]:hi[1], lo[2]:hi[2]].astype(np.float32)
    if up > 1:
        sub = ndimage.zoom(sub, up, order=1)
    sub = ndimage.gaussian_filter(sub, sigma=0.55 * up)
    sub = np.pad(sub, 1)
    v, f, _, _ = measure.marching_cubes(sub, 0.5)
    v = (v - 1) / up + lo - (up - 1) / (2 * up)  # zurück in Voxelkoordinaten
    v = nib.affines.apply_affine(affine, v)       # Weltkoordinaten in mm (RAS)
    m = trimesh.Trimesh(v, f, process=True)
    # nur zusammenhängende Teile ab sinnvoller Größe behalten
    parts = m.split(only_watertight=False)
    parts = [p for p in parts if len(p.faces) > 200]
    m = trimesh.util.concatenate(parts) if parts else m
    trimesh.smoothing.filter_taubin(m, lamb=0.5, nu=-0.53, iterations=8)
    if len(m.faces) > target:
        m = m.simplify_quadric_decimation(face_count=target)
    m.fix_normals()
    return m


def main():
    img = nib.as_closest_canonical(nib.load(SEG))
    seg = np.asarray(img.dataobj).astype(np.int16)
    aff = img.affine
    os.makedirs(OUT, exist_ok=True)
    meshes, blobs, offset = [], [], 0
    allv = []
    built = []
    for key, name, labels, group, target in GROUPS:
        m = surface(seg, labels, aff, target)
        if m is None:
            print("leer:", name)
            continue
        vol = float(np.isin(seg, labels).sum() * abs(np.linalg.det(aff[:3, :3])))
        built.append((key, name, group, m, vol))
        allv.append(m.vertices)
        print(f"{name}: {len(m.faces)} Dreiecke, {vol/1000:.1f} cm³")
    brain_v = np.vstack(allv)
    brain_extent = brain_v.max(0) - brain_v.min(0)
    allv = np.vstack(allv)
    bmin, bmax = allv.min(0), allv.max(0)
    span = bmax - bmin
    files = {"brain": []}
    offs = {"brain": 0}
    for key, name, group, m, vol in built:
        fkey = "brain"
        q = np.round((m.vertices - bmin) / span * 65535).astype(np.uint16)
        pos = q.tobytes()
        if len(pos) % 4:
            pos += b"\0\0"
        idx = m.faces.astype(np.uint32).tobytes()
        o = offs[fkey]
        meshes.append({"key": key, "name": name, "group": group, "volume_ml": round(vol / 1000, 2), "file": fkey,
                       "pos": [o, len(m.vertices)], "idx": [o + len(pos), len(m.faces) * 3]})
        files[fkey] += [pos, idx]
        offs[fkey] += len(pos) + len(idx)
    brain = np.isin(seg, [l for g in GROUPS[:2] for l in g[2]] + [7, 8, 46, 47, 16, 14, 15])
    vox = abs(np.linalg.det(aff[:3, :3]))
    meta = {"bmin": bmin.round(3).tolist(), "span": span.round(3).tolist(), "meshes": meshes,
            "files": {k: f"{k}.b64.txt" for k in files if files[k]},
            "total_ml": round(float(brain.sum() * vox / 1000), 1),
            "extent_mm": brain_extent.round(1).tolist(),
            "brain_center": ((brain_v.max(0) + brain_v.min(0)) / 2).round(2).tolist()}
    for k, parts in files.items():
        if parts:
            with open(f"{OUT}/{k}.b64.txt", "wb") as fh:
                fh.write(base64.b64encode(b"".join(parts)))
            print(f"{k}.b64.txt:", round(os.path.getsize(f"{OUT}/{k}.b64.txt") / 1e6, 1), "MB")
    with open(f"{OUT}/brain.json", "w") as fh:
        json.dump(meta, fh, ensure_ascii=False)
    # STL für den 3D-Druck, 1:1 in Millimetern
    os.makedirs("daten/export", exist_ok=True)
    by = {k: m for k, _, _, m, _ in built}
    trimesh.util.concatenate([by[k] for k in ("lh", "rh", "cb", "bs") if k in by]).export("daten/export/gehirn_1zu1.stl")
    print("Ausdehnung (mm, R-L / P-A / I-S):", meta["extent_mm"], "Gesamt:", meta["total_ml"], "ml")


if __name__ == "__main__":
    main()
