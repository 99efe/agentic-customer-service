#!/bin/zsh
cd "${0:A:h:h}" || exit 1
export PATH="/opt/homebrew/bin:/usr/local/bin:/Applications/Ollama.app/Contents/Resources:$PATH"
export PYTHONDONTWRITEBYTECODE=1
failed=0
for f in demo/Agentic_AI.pptx demo/Sistem_Demosu.mp4 demo/Musteri_Sohbeti.mp4 demo/Kayitli_Demo.html; do
  if [[ -s "$f" ]]; then echo "Dosya var  $f"; else echo "Eksik  $f"; failed=1; fi
done
if [[ "$failed" == 1 ]]; then exit 1; fi
base=""
if [[ -r local/runtime.txt ]]; then base="$(<local/runtime.txt)"; fi
for p in .venv/bin/python3 "${base:-.}/.venv/bin/python3" python3.12 python3.11 python3; do
 if "$p" -c 'import sys; assert sys.version_info >= (3,11);import sqlite_vec;from mcp import Client;from mcp.server import MCPServer' >/dev/null 2>&1; then
   py="$p"; break
 fi
done
if [[ -z "$py" ]]; then
 echo "Canlı ajanlar için Python 3.11+ ve MCP 2.3.0 ve sqlite-vec birlikte gerekli. README.md içindeki kurulumu kontrol et."
 echo "Yedekler hazırsa Kayitli_Demo.html veya videoyu açabilirsin."
 exit 1
fi
echo "Python ve MCP bulundu  $py"
"$py" -c 'from run_presentation import local_available;import sys;sys.exit(0 if local_available() else "11435 üzerinde Qwen3 8B görünmüyor. Önce başlatıcıyı çalıştır ve tekrar kontrol et.")' || exit 1
echo "Qwen3 8B hazır."
"$py" -c 'import sys;sys.path.insert(0,"src");from supportlab.rag import semantic_search;r=semantic_search("Çantamın fermuarı bozuk geldi.");print("Arama modu",r["mode"]);sys.exit(0 if r["mode"]=="semantic" and r["sources"] and r["sources"][0]["id"]=="RET-04" else 1)' || {
 echo "Vektör araması hazır değil. Ollama, Qwen3 Embedding, sqlite-vec ve dizini kontrol et. docs/arama.md dosyasına bak."
 exit 1
}
"$py" -c 'from run_presentation import customer, model_available; assert model_available(customer.MODEL), "Qwen3 4B bulunamadı. MacBook_Hazirla.command ile kurulumu tamamla."' || exit 1
echo "Müşteri sohbeti için Qwen3 4B hazır."
"$py" scripts/inspect_evidence.py P01 || exit 1
echo "Son kontrol için tarayıcıda Yeni çalışma ile P01 ve P06’yı dene."
