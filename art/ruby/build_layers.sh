#!/bin/bash
# See-through output -> cleaned PSDs for Ruby. Run after run_st.sh; writes /mnt/e/rig_projects/ruby/<pose>/<pose>.psd
# Every moving part already comes out as its own See-through layer: the stretch's arms (one `arms` layer,
# riding the chest), the thumbs-up arm (done: arm_r) and the tapping arm (working: arm_r).
set -e
cd "$(dirname "$0")"
P=~/.venvs/omalr/bin/python; T=../tools; R=/mnt/e/rig_projects/ruby
$P $T/build_psd.py omalr_ruby_reading src/omalr_ruby_alpha.png alpha $R/reading reading > /dev/null
for p in bored working done; do
  WHITE_INSIDE=1 $P $T/build_psd.py omalr_ruby_$p src/omalr_ruby_$p.png white $R/$p $p > /dev/null
done
# working: the tapping finger must stay in front of the tablet (`prop`) when it dips onto the screen
$P $T/move_layer.py $R/working/working.psd arm_r above prop
