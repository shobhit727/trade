export PYTHONPATH=.:src:research/money_v3/v8_released_models
F=research/money_v3/v8_released_models/fc_kronos.py
while [ -n "$1" ] && kill -0 $1 2>/dev/null; do sleep 20; done
nice python -u $F nse mini 256 5
nice python -u $F niftyd mini 400 10
nice python -u $F nifty mini 400 10 4
nice python -u $F crypto mini 256 3
nice python -u research/money_v3/v8_released_models/fc_other.py chronos
nice python -u research/money_v3/v8_released_models/fc_other.py exaone
nice python -u research/money_v3/v8_released_models/eval.py
nice python -u $F nse small 256 5 4 8
nice python -u research/money_v3/v8_released_models/eval.py
echo CHAIN-END
