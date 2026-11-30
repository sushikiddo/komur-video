#!/bin/bash
# Kömür Video uygulamasını Mac'te başlatır ve tarayıcıda açar (Video Yap.bat'in Mac karşılığı).
cd "$(dirname "$0")"
if curl -m 2 -s -o /dev/null http://127.0.0.1:8765/; then
  open http://127.0.0.1:8765/
  echo "Uygulama zaten açık: http://127.0.0.1:8765/"
  exit 0
fi
python3 -m app.server
