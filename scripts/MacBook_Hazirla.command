#!/bin/zsh
# Kişisel kurulum. İndirmeden önce kullanıcıya sorar. Proje dosyası göndermez.
set -e
cd "${0:A:h:h}"
export PATH="/opt/homebrew/bin:/usr/local/bin:/Applications/Ollama.app/Contents/Resources:$PATH"
export OLLAMA_HOST=127.0.0.1:11435 OLLAMA_NO_CLOUD=1
if [[ ! -x .venv/bin/python3 ]]; then
  for p in python3.12 python3.11 python3; do
    if "$p" -c 'import sys;assert sys.version_info>=(3,11)' 2>/dev/null; then py="$p";break;fi
  done
  if [[ -z "$py" ]]; then echo 'Önce Python 3.12 kur https://www.python.org/downloads/macos/'; exit 1; fi
fi
if ! command -v ollama >/dev/null; then echo 'Önce Ollama kur https://ollama.com/download/mac';exit 1;fi
echo 'İlk kurulum için internet ve disk alanı gerekir. Proje içinde .venv oluşturulur, eksikse MCP, sqlite-vec, Qwen3 4B, Qwen3 8B ve Qwen3 Embedding 0.6B indirilir (modeller yaklaşık 8,5 GB).'
read "answer?Bu bilgisayarda kuruluma devam etmek için EVET yazıp Enter tuşuna bas  "
[[ "$answer" == EVET ]] || exit 0
if [[ ! -x .venv/bin/python3 ]]; then "$py" -m venv .venv; fi
.venv/bin/python3 -m pip install -r requirements.txt
if ! curl -fsS --noproxy '*' http://127.0.0.1:11435/api/tags >/dev/null 2>&1; then
  ollama serve >/dev/null 2>&1 &
  pid=$!
  trap 'kill "$pid" 2>/dev/null || true' EXIT
  for attempt in {1..40}; do curl -fs --noproxy '*' http://127.0.0.1:11435/api/tags >/dev/null && break; sleep .4; done
fi
ollama show qwen3:4b >/dev/null 2>&1 || ollama pull qwen3:4b
ollama show qwen3:8b >/dev/null 2>&1 || ollama pull qwen3:8b
.venv/bin/python3 -B -c 'from run_presentation import local_available; assert local_available(), "Model doğrulanamadı"'
ollama show qwen3-embedding:0.6b >/dev/null 2>&1 || ollama pull qwen3-embedding:0.6b
.venv/bin/python3 -B scripts/index_policies.py
./scripts/Mac_Kontrol.command
echo "Kontrol tamam. Şimdi Baslat.command dosyasını aç."
