#!/usr/bin/env bash
set -u
cd /home/user/trade; export PYTHONPATH=. OMP_NUM_THREADS=1
M=research.money_v3.hundred.h4_options
printf '%s\n' "b1 h01" "b1 h02" "b2" "b3 h07" "b3 h10" "b3 h14" "b1 h06" "b1 h03" "b1 h04" "b1 h05" "b3 h11" "b3 h12" "b3 h13" "b3 h16" |
  xargs -P 4 -I{} sh -c 'set -- {}; python3 -m '$M'.$1 $2 > data/h4/$1_$2.log 2>&1; echo done {}'
