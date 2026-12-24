cd /home/user/trade; export PYTHONPATH=. OMP_NUM_THREADS=1; M=research.money_v3.hundred.h4_options
printf '%s\n' "b5 -" "b2 -" "b3 h11" "b3 h13" "b3 h16" "b4 h18" | xargs -P 6 -I{} sh -c 'set -- {}; a=$2; [ "$a" = - ] && a=; python3 -W ignore -m '$M'.$1 $a > data/h4/$1_$2.log 2>&1; echo done {}'
echo ALL
