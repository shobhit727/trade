python h.py nse > data/h_nse.log 2>&1 && python g.py nse > data/g_nse.log 2>&1
python h.py crypto > data/h_crypto.log 2>&1 && python g.py crypto > data/g_crypto.log 2>&1
python plant2.py > data/plant2.log 2>&1
python opt.py > data/opt.log 2>&1
echo ALLDONE > data/chain.done
