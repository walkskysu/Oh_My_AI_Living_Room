#!/bin/bash
# See-through output -> cleaned PSDs for Nova. Run after run_st.sh; writes /mnt/e/rig_projects/nova/<pose>/<pose>.psd
# Every moving part already comes out as its own See-through layer: the raised fist (bored: arm_r) and the
# V-sign arm (done: arm_r); the controller / phone (`prop`) and the other arm ride the chest.
set -e
cd "$(dirname "$0")"
P=~/.venvs/omalr/bin/python; T=../tools; R=/mnt/e/rig_projects/nova
$P $T/build_psd.py omalr_nova_reading src/omalr_nova_alpha.png alpha $R/reading reading > /dev/null
for p in bored working done; do
  WHITE_INSIDE=1 $P $T/build_psd.py omalr_nova_$p src/omalr_nova_$p.png white $R/$p $p > /dev/null
done
