#!/bin/bash
mkdir -p /logs/verifier
python3 /tests/verify.py --url http://world:8000 --token "$(cat /tests/admin_token)" --out-dir /logs/verifier
if [ ! -f /logs/verifier/reward.txt ]; then
  echo 0 > /logs/verifier/reward.txt
fi
