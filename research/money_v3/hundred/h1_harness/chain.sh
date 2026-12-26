cd "$(dirname "$0")"; export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
(python xs.py plant > data/xs_plant.log 2>&1; python opt.py > data/opt.log 2>&1) &
(python xs.py nse > data/xs_nse.log 2>&1; python xs.py crypto > data/xs_crypto.log 2>&1) &
wait
python h.py nse 4 > data/h_nse.log 2>&1 && python g.py nse > data/g_nse.log 2>&1
python h.py crypto > data/h_crypto.log 2>&1 && python g.py crypto > data/g_crypto.log 2>&1
touch data/chain.done
