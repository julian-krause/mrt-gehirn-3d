# MRT → 3D-Gehirn

Vom DICOM-Ordner auf der Patienten-CD zu einem drehbaren 3D-Modell des eigenen Gehirns im Browser, Maßstab 1:1 in Millimetern, plus STL-Datei für den 3D-Druck.

```
DICOM-CD ──► NIfTI ──► SynthSeg-Segmentierung ──► Oberflächen (Marching Cubes) ──► Three.js-Viewer / STL
   01              02                                03                                viewer/
```

Das Repo enthält nur Code. Scans, Segmentierungen, Meshes und Messwerte werden lokal unter `daten/` und `viewer/` erzeugt und sind per `.gitignore` ausgeschlossen.

## Was der Viewer kann

- Großhirnhälften, weiße Substanz, Kleinhirn, Hirnstamm, Ventrikel und tiefe Kerne (Thalamus, Putamen, Hippocampus, Amygdala …) einzeln ein- und ausblenden
- Volumen jeder Struktur in ml
- Schnittebene sagittal, koronar oder axial durch das Modell schieben
- Standardansichten, langsames Drehen, Maßstabsbalken in mm

## Ablauf

### Vorbereitung

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
```

Den Inhalt der MRT-CD (Ordner mit `DICOMDIR`) nach `daten/` kopieren, z. B. `daten/VOL1/DICOMDIR`.

### 1. DICOM → NIfTI

```bash
# Serien auflisten
.venv/bin/python pipeline/01_dicom_zu_nifti.py daten/VOL1/DICOMDIR
# gewünschte Serie(n) umwandeln: Seriennummer:Name
.venv/bin/python pipeline/01_dicom_zu_nifti.py daten/VOL1/DICOMDIR 202:FLAIR_sag
```

Am besten eignet sich eine 3D-Sequenz (z. B. 3D-FLAIR oder 3D-T1) mit dünnen Schichten. Der Konverter liest nur Geometrie und Pixelwerte und rechnet die DICOM-Koordinaten (LPS) in NIfTI (RAS) um.

### 2. Segmentierung mit SynthSeg

[SynthSeg](https://github.com/BBillot/SynthSeg) neben dieses Repo klonen, Modell und Umgebung nach dessen Anleitung einrichten, dann:

```bash
bash pipeline/02_synthseg.sh daten/nifti/FLAIR_sag.nii.gz
```

SynthSeg funktioniert mit jedem Kontrast und jeder Auflösung und liefert ein 1-mm-Labelbild mit den FreeSurfer-Strukturen. Auf einem Laptop-CPU dauert das 10–30 Minuten.

### 3. Labelbild → 3D-Oberflächen

```bash
.venv/bin/python pipeline/03_gehirn_mesh.py daten/synthseg/seg.nii.gz
```

Je Struktur: Labels zusammenfassen, 2-fach hochsampeln, glätten, Marching Cubes, zurück in Weltkoordinaten (mm), Taubin-Glättung, Dezimierung. Die Vertices werden auf 16 Bit quantisiert und als Base64 für den Viewer gespeichert. Zusätzlich entsteht `daten/export/gehirn_1zu1.stl`.

### 4. Ansehen

```bash
cd viewer && python3 -m http.server 8000
```

Dann <http://localhost:8000> öffnen.

## Hinweis

Spielprojekt zur Visualisierung, kein Medizinprodukt und kein Diagnosewerkzeug. Wer eigene Scans verarbeitet: Die DICOM-Dateien enthalten Name, Geburtsdatum und weitere Patientendaten. Rohdaten und Ergebnisse deshalb nicht hochladen.

## Danksagung

- [SynthSeg](https://github.com/BBillot/SynthSeg) – B. Billot et al., *SynthSeg: Segmentation of brain MRI scans of any contrast and resolution without retraining*, Medical Image Analysis 2023
- [three.js](https://threejs.org), [nibabel](https://nipy.org/nibabel/), [pydicom](https://pydicom.github.io), [scikit-image](https://scikit-image.org), [trimesh](https://trimesh.org)
