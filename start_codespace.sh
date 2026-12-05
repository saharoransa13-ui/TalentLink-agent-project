#!/usr/bin/env bash
# Start TalentLink inside a GitHub Codespace.
# First time: upload codespace_data.zip (made by make_codespace_data.bat on your PC)
# to the project folder, then run:  bash start_codespace.sh
set -e
cd "$(dirname "$0")"

if [ -f codespace_data.zip ]; then
  echo "Unpacking the knowledge base (RAG) from codespace_data.zip ..."
  python - <<'PY'
import pathlib, zipfile
# Windows zips may use "\" in names; files go into data/.
with zipfile.ZipFile("codespace_data.zip") as z:
    for info in z.infolist():
        name = info.filename.replace("\\", "/")
        if name.endswith("/") or ".." in name.split("/"):
            continue
        target = pathlib.Path("data") / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(z.read(info))
PY
  rm codespace_data.zip
fi
if [ ! -d data/knowledge_base ]; then
  echo "Note: data/knowledge_base is missing, so the assistant has no RAG and"
  echo "recommendations come from the small catalogue. Upload codespace_data.zip first."
fi
if [ -z "$OPENAI_API_KEY" ]; then
  echo "Note: OPENAI_API_KEY is not set. Add it as a Codespaces secret (see README)."
fi

# Make the website link public, so anyone with the link can open it.
if [ -n "$CODESPACE_NAME" ]; then
  gh codespace ports visibility 8000:public -c "$CODESPACE_NAME" >/dev/null 2>&1 \
    && echo "Port 8000 is public." \
    || echo "Make port 8000 public yourself: Ports tab -> right-click 8000 -> Port Visibility -> Public."
  echo "Website: https://${CODESPACE_NAME}-8000.${GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN:-app.github.dev}/"
fi

# --proxy-headers: each visitor gets their own rate limit (Codespaces sits behind a proxy).
exec python -m uvicorn backend.main:app --host 0.0.0.0 --port 8000 --proxy-headers --forwarded-allow-ips='*'
