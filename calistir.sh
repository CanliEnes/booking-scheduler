#!/usr/bin/env sh
# Simülasyon: ./calistir.sh baslangic.json talepler.jsonl > sonuclar.jsonl
# Canlı mod : ./calistir.sh baslangic.json talepler.jsonl --canli > gunluk.jsonl
DIZIN="$(cd "$(dirname "$0")" && pwd)"
for PY in python3 python3.14 python3.13 python3.12 python3.11 python; do
    if "$PY" -c "import sys; sys.exit(sys.version_info < (3, 11))" >/dev/null 2>&1; then
        exec "$PY" "$DIZIN/calistir.py" "$@"
    fi
done
if command -v py >/dev/null 2>&1; then
    exec py -3 "$DIZIN/calistir.py" "$@"
fi
echo "Python 3.11 veya üzeri bulunamadı." >&2
exit 1
