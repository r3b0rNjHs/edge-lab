#!/usr/bin/env bash
# Descarga los datos públicos de Binance (data.binance.vision) usados en los backtests.
# Uso (desde la raíz del repositorio): bash research/download_data.sh
# Nota: Binance bloquea su API a algunas regiones, pero data.binance.vision es un archivo público.
set -euo pipefail
W=research/work/data
mkdir -p $W/{csv,k,h,m5,d4,fr}
get() { curl -s -f -m 60 -o "$2/$(basename "$1")" "$1" || true; }
B=https://data.binance.vision/data
for s in BTCUSDT ETHUSDT SOLUSDT; do for y in 2020 2021 2022 2023 2024 2025 2026; do for m in 01 02 03 04 05 06 07 08 09 10 11 12; do
  get "$B/futures/um/monthly/fundingRate/$s/$s-fundingRate-$y-$m.zip" $W/csv; done; done; done
for s in BTCUSDT ETHUSDT; do for y in $(seq 2017 2026); do for m in 01 02 03 04 05 06 07 08 09 10 11 12; do
  get "$B/spot/monthly/klines/$s/1d/$s-1d-$y-$m.zip" $W/k; done; done; done
for s in BTCUSDT ETHUSDT; do for y in 2023 2024 2025 2026; do for m in 01 02 03 04 05 06 07 08 09 10 11 12; do
  get "$B/spot/monthly/klines/$s/1h/$s-1h-$y-$m.zip" $W/h; done; done; done
for y in 2025 2026; do for m in 01 02 03 04 05 06 07 08 09 10 11 12; do
  get "$B/spot/monthly/klines/BTCUSDT/5m/BTCUSDT-5m-$y-$m.zip" $W/m5; done; done
for s in BTCUSDT ETHUSDT SOLUSDT BNBUSDT XRPUSDT ADAUSDT DOGEUSDT AVAXUSDT LINKUSDT LTCUSDT DOTUSDT TRXUSDT LUNAUSDT FTTUSDT MATICUSDT ATOMUSDT; do
  for y in $(seq 2018 2026); do for m in 01 02 03 04 05 06 07 08 09 10 11 12; do
  get "$B/spot/monthly/klines/$s/1d/$s-1d-$y-$m.zip" $W/d4; done; done; done
for s in 1000PEPEUSDT ADAUSDT APTUSDT ARBUSDT ATOMUSDT AVAXUSDT BCHUSDT BNBUSDT BTCUSDT DOGEUSDT DOTUSDT ETHUSDT FILUSDT INJUSDT LINKUSDT LTCUSDT NEARUSDT OPUSDT ORDIUSDT SEIUSDT SOLUSDT SUIUSDT TIAUSDT TRXUSDT WIFUSDT WLDUSDT XRPUSDT; do
  for y in 2023 2024 2025 2026; do for m in 01 02 03 04 05 06 07 08 09 10 11 12; do
  get "$B/futures/um/monthly/fundingRate/$s/$s-fundingRate-$y-$m.zip" $W/fr; done; done; done
for d in csv k h m5 d4 fr; do (cd $W/$d && for f in *.zip; do unzip -o -q "$f"; done); done
echo "Datos en $W"
