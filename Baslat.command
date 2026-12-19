#!/bin/zsh
set -e
export PATH="/opt/homebrew/bin:/usr/local/bin:/Applications/Ollama.app/Contents/Resources:$PATH"
cd "${0:A:h}"
export PYTHONDONTWRITEBYTECODE=1
# Optional paths on a Mac that already has a separate runtime installed.
if [[ -r local/runtime.txt ]]; then
  base="$(<local/runtime.txt)"
  if [[ -x "$base/.venv/bin/python3" && -x "$base/tools/local-model/runtime/ollama" ]]; then
    export DEMO_PY="$base/.venv/bin/python3"
    export DEMO_OLLAMA="$base/tools/local-model/runtime/ollama"
    export OLLAMA_MODELS="$base/tools/local-model/models"
  fi
fi
py=".venv/bin/python3"
if [[ ! -x "$py" && -n "$DEMO_PY" ]]; then py="$DEMO_PY"; fi
if [[ ! -x "$py" ]]; then py="$(command -v python3 || true)"; fi
ports=(8712 8713 8714)
service=shop-v5
launch_args=()
if [[ "$1" == "--staff" ]]; then
  ports=(8720 8721 8722)
  service=desk-v5
  launch_args=(--staff)
fi
if [[ ! -x "$py" ]] || ! "$py" -c 'import sys;assert sys.version_info>=(3,11)' >/dev/null 2>&1; then
  echo 'Python 3.11+ gerekli. Lütfen kurulumu kontrol edin.'
  if [[ "$service" == desk-v5 ]]; then open demo/Kayitli_Demo.html; else open demo/Musteri_Sohbeti.mp4; fi
  exit 0
fi
# Eski sunum açıksa onu kapatmadan güncel sürüm için ikinci portu seç.
for port in "${ports[@]}"; do
  url="http://127.0.0.1:$port"
  if curl --noproxy '*' -fsS --max-time 2 "$url/health" 2>/dev/null | grep -q "$service"; then
    echo "Güncel demo açık  $url"
    open "$url/"
    exit 0
  fi
  if ! curl --noproxy '*' -s --max-time 2 "$url/" >/dev/null; then break; fi
  if [[ "$port" == "${ports[-1]}" ]]; then
    echo "Üç port da kullanımda. Önceki demo terminalinde Ctrl+C ile durdurup tekrar dene."
    exit 1
  fi
done
if ! curl --noproxy '*' --max-time 2 -sf http://127.0.0.1:11435/api/tags >/dev/null; then
 if [[ -n "$DEMO_OLLAMA" && -x "$DEMO_OLLAMA" ]] || command -v ollama >/dev/null; then
   OLLAMA_HOST=127.0.0.1:11435 OLLAMA_NO_CLOUD=1 "${DEMO_OLLAMA:-ollama}" serve >/dev/null 2>&1 &
   pid=$!
   trap 'kill "$pid" 2>/dev/null || true' EXIT
   for attempt in {1..35}; do curl --noproxy '*' --max-time 2 -sf http://127.0.0.1:11435/api/tags >/dev/null && break; sleep .2; done
 fi
fi
( for attempt in {1..30}; do
   if curl --noproxy '*' --max-time 2 -sf "$url/health" | grep -q "$service"; then open "$url/"; exit; fi
   sleep .3
 done
 echo "Sunucu yanıt vermedi. Kayıtlı demo açılıyor."
 if [[ "$service" == desk-v5 ]]; then open demo/Kayitli_Demo.html; else open demo/Musteri_Sohbeti.mp4; fi ) &
echo "Pencereyi açık tutun. Durdurmak için Ctrl+C."
"$py" run_presentation.py --port "$port" "${launch_args[@]}"
