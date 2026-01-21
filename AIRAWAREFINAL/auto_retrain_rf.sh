#!/bin/bash
source /home/qwerty/airenv/bin/activate
cd /home/qwerty/AirAware

python3 train_rf_forecast.py classroom
python3 train_rf_forecast.py laboratory
python3 rf_forecast_generate.py

chmod +x /home/qwerty/AirAware/retrain_rf.sh
