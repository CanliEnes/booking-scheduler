#!/usr/bin/env sh
# Web arayüzünü başlatır: http://localhost:8765
DIZIN="$(cd "$(dirname "$0")" && pwd)"
for PY in python3 python; do
    if "$PY" -c "import sys; sys.exit(sys.version_info < (3, 11))" >/dev/null 2>&1; then
        ( sleep 1; (xdg-open http://localhost:8765 || open http://localhost:8765) >/dev/null 2>&1 ) &
        exec "$PY" "$DIZIN/web/sunucu_web.py" "$@"
    fi
done
echo "Python 3.11 veya üzeri bulunamadı." >&2
exit 1
