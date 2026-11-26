#!/usr/bin/env bash
# Schritt 2: Gehirn mit SynthSeg in anatomische Strukturen segmentieren.
#
# SynthSeg (https://github.com/BBillot/SynthSeg) einmalig neben dieses Repo klonen, das Modell
# synthseg_1.0.h5 nach SynthSeg/models legen und eine Python-3.10-Umgebung mit TensorFlow anlegen
# (siehe README von SynthSeg). Läuft auf der CPU, ein 3D-Scan braucht je nach Rechner 10–30 Minuten.
#
# Aufruf: bash pipeline/02_synthseg.sh daten/nifti/FLAIR_sag.nii.gz
set -euo pipefail
EIN="$(cd "$(dirname "${1:?Pfad zum NIfTI-Volumen angeben}")" && pwd)/$(basename "$1")"
SYNTHSEG="${SYNTHSEG:-../SynthSeg}"
OUT="$(pwd)/daten/synthseg"
mkdir -p "$OUT"
cd "$SYNTHSEG"
.venv/bin/python scripts/commands/SynthSeg_predict.py --v1 \
  --i "$EIN" --o "$OUT/seg.nii.gz" --vol "$OUT/volumes.csv" --resample "$OUT/bild_1mm.nii.gz" --threads 4
echo "Segmentierung: $OUT/seg.nii.gz"
