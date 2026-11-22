#!/bin/bash
cd /home/wenli/science/Analogy-Based
.venv/bin/python scripts/raw-direct.py --execute 2>&1 | tee -a runs/chart-raw-v12/run.log
echo "EXIT: $?" >> runs/chart-raw-v12/run.log
