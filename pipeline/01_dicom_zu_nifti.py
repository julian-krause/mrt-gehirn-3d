"""Schritt 1: DICOM-Serien von der Patienten-CD in NIfTI-Volumen umwandeln.

Ohne Argumente listet das Skript alle Serien im DICOMDIR auf (Nummer, Beschreibung, Schichtzahl).
Mit Zuordnungen "Seriennummer:Name" wandelt es die gewünschten Serien um.

Aufruf:
  python pipeline/01_dicom_zu_nifti.py daten/VOL1/DICOMDIR
  python pipeline/01_dicom_zu_nifti.py daten/VOL1/DICOMDIR 203:FLAIR_sag 204:FLAIR_tra

Ausgabe: daten/nifti/<Name>.nii.gz (Weltkoordinaten in mm, RAS)

Es werden nur Bildgeometrie und Pixelwerte übernommen, keine Patientendaten aus dem DICOM-Header.
"""
import os
import sys
from collections import defaultdict

import nibabel as nib
import numpy as np
import pydicom
from pydicom.fileset import FileSet

OUT = "daten/nifti"


def serien(fs):
    s = defaultdict(list)
    for inst in fs:
        if inst.DirectoryRecordType == "IMAGE":
            s[str(inst.SeriesNumber)].append(inst)
    return s


def umwandeln(instanzen, ziel):
    ds = [i.load() for i in instanzen]
    ds = [d for d in ds if hasattr(d, "ImagePositionPatient")]
    o = np.array(ds[0].ImageOrientationPatient, float)
    r, c = o[:3], o[3:]
    n = np.cross(r, c)
    ds.sort(key=lambda d: np.dot(n, np.array(d.ImagePositionPatient, float)))
    p0 = np.array(ds[0].ImagePositionPatient, float)
    p1 = np.array(ds[-1].ImagePositionPatient, float)
    dz = np.dot(n, p1 - p0) / max(len(ds) - 1, 1)
    ps = [float(x) for x in ds[0].PixelSpacing]
    vol = np.stack([d.pixel_array.astype(np.float32) * float(getattr(d, "RescaleSlope", 1) or 1)
                    + float(getattr(d, "RescaleIntercept", 0) or 0) for d in ds], -1)
    vol = vol.transpose(1, 0, 2)  # (Spalten = x entlang r, Zeilen = y entlang c, Schichten)
    aff = np.eye(4)
    aff[:3, 0] = r * ps[1]
    aff[:3, 1] = c * ps[0]
    aff[:3, 2] = n * dz
    aff[:3, 3] = p0
    aff = np.diag([-1, -1, 1, 1]) @ aff  # DICOM (LPS) -> NIfTI (RAS)
    nib.save(nib.Nifti1Image(vol, aff), ziel)
    print(ziel, vol.shape, "".join(nib.aff2axcodes(aff)))


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    fs = FileSet(pydicom.dcmread(sys.argv[1]))
    s = serien(fs)
    if len(sys.argv) == 2:
        for nr in sorted(s, key=int):
            d = s[nr][0].load()
            print(f"{nr:>6}  {len(s[nr]):>4} Bilder  {getattr(d, 'SeriesDescription', '')}")
        return
    os.makedirs(OUT, exist_ok=True)
    for arg in sys.argv[2:]:
        nr, name = arg.split(":", 1)
        umwandeln(s[nr], f"{OUT}/{name}.nii.gz")


if __name__ == "__main__":
    main()
