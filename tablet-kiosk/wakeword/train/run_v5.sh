#!/bin/sh
# features for the user tablet clips, then train v5 (best weights tested+exported), then export last weights
set -e
cd /opt/voice/train/claude-mww
F="nice -n 15 venv/bin/python src/feat.py"
rm -rf data/features/user_pos data/features/user_hey data/features/user_neg
$F user_pos user_pos aligned
$F user_hey user_hey aligned
$F user_neg user_neg whole
sh src/train.sh src/train_v5.yaml 1
cp runs/v5/tflite_stream_state_internal_quant/stream_state_internal_quant.tflite runs/v5/best.tflite
sh src/train.sh src/train_v5.yaml 0 last_weights
cp runs/v5/tflite_stream_state_internal_quant/stream_state_internal_quant.tflite runs/v5/last.tflite
echo ALL_DONE
