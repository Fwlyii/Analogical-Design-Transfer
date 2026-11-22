#!/bin/bash
cd /home/wenli/science/Analogy-Based
.venv/bin/python scripts/formal-pilot.py --config config.thuvis.toml --execute \
  --out runs/chart-formal-v11 \
  --briefs b-co2pc,b-lifeexp,b-internet,b-renew,b-landuse,b-co2world,b-lifeworld,b-poverty,b-literacy,b-meat \
  --reviewers sol=codex/gpt-6.1-sol,dspro=deepseek/deepseek-v4-pro --review-tokens 32000 --review-timeout 600 \
  2>&1 | tee runs/chart-formal-v11/run.log
echo "EXIT: $?" >> runs/chart-formal-v11/run.log
