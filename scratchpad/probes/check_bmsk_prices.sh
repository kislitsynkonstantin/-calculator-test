#!/usr/bin/env bash
# Локальные контрольные суммы. Нужны Python с Playwright и openpyxl, Chromium и LibreOffice.
set -eu
cd "$(dirname "$0")/../.."
export BM_ROOT="$PWD"
command -v soffice >/dev/null || { echo "Нет LibreOffice для пересчёта Excel" >&2; exit 1; }
status=0
for check in kit_price kb_saved_sum steam_excel; do
  echo "=== $check ==="
  python3 "scratchpad/probes/check_$check.py" || status=1
done
exit "$status"
