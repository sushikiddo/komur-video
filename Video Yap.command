#!/bin/bash
# Kömür Video uygulamasını Mac'te başlatır ve tarayıcıda açar (Video Yap.bat'in Mac karşılığı).
cd "$(dirname "$0")"
URL=http://127.0.0.1:8765
if curl -m 2 -s -o /dev/null "$URL/"; then
  # Port dolu: gerçekten Kömür mü, yoksa başka bir proje mi? Yalnız Kömür'de /api/status vardır.
  if [ "$(curl -m 2 -s -o /dev/null -w '%{http_code}' "$URL/api/status")" = "200" ]; then
    open "$URL/"
    echo "Uygulama zaten açık: $URL/"
    exit 0
  fi
  echo "8765 portunu başka bir program kullanıyor, Kömür açılamadı:"
  for pid in $(lsof -t -iTCP:8765 -sTCP:LISTEN); do
    echo "  $(ps -o command= -p "$pid" | cut -c1-120)"
    echo "  klasör: $(lsof -a -p "$pid" -d cwd -Fn | sed -n 's/^n//p')"
  done
  echo "O programı kapatıp bu dosyayı yeniden aç."
  read -r -p "Kapatmak için Enter'a bas..."
  exit 1
fi
python3 -m app.server
