#!/bin/zsh
cd "${0:A:h:h}"
if [[ -x "/Applications/Visual Studio Code.app/Contents/Resources/app/bin/code" ]]; then
 exec "/Applications/Visual Studio Code.app/Contents/Resources/app/bin/code" -n . -g src/supportlab/customer.py:190 run_presentation.py:320 artifacts/semantic-review/Chat_3101.json:1 src/supportlab/customer.py:27 src/supportlab/order_codes.py:20 src/supportlab/intent.py:38 src/supportlab/customer.py:116 src/supportlab/chat_rag.py:80 src/supportlab/mcp_server.py:28 src/supportlab/vectors.py:62 src/supportlab/rag.py:65 src/supportlab/local_llm.py:10 src/supportlab/returns.py:44 run_presentation.py:139 src/supportlab/analyst.py:26 src/supportlab/agents.py:211
else
 open .
fi
