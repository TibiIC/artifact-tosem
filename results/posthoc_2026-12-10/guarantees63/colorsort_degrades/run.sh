#!/bin/bash
# Degrades over every trivial solution of a trace: degrades.py on each spec_*.spectra (one process per trace).
T=/vol/bitbucket/tg4018; E=$T/exp_2026-12-08_fixed_cs
set +u; source $E/search_env.sh > /dev/null 2>&1; cd $E/art/code
BL=$T/exp_2026-12-08_baseline_cs/art/code/tests/test_files/out/trivial_solutions/punch_2026-12-08/all
R9=$T/exp_2026-11-26_r9/SpecRepair/tests/test_files/out/trivial_solutions/2026-11-26/all/colorsort_trace2
for t in 0 1 3 4; do nice -n 19 python3 $E/degrades.py colorsort $BL/colorsort_trace$t/spec_*.spectra > $E/degrades/t$t.txt 2>&1 & done
# ColorSort 2 check against the paper (1--8 of 52), without spec_7-10 (the four that removed the initial guarantee)
nice -n 19 python3 $E/degrades.py colorsort $(ls $R9/spec_*.spectra | grep -v -E "spec_(7|8|9|10)\.spectra") > $E/degrades/t2_r9_noini.txt 2>&1 &
wait
