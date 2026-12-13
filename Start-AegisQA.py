"""Start the loopback AegisQA pilot from a clean checkout."""
import http.client
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

home = Path(__file__).resolve().parent
os.chdir(home)
env = os.environ.copy()
env.update(AEGIS_PORT="60638", PYTHONUTF8="1", AEGIS_LLM="llama",
           PYTHONPATH=os.pathsep.join(str(home / p) for p in (".pilot/runtime", ".deps", ".inference")))

def listening(port):
    with socket.socket() as sock:
        return sock.connect_ex(("127.0.0.1", port)) == 0

def start(command, port):
    if listening(port):
        return
    log_dir = home / ".pilot"
    log_dir.mkdir(exist_ok=True)
    log = (log_dir / f"start-{port}.log").open("ab")
    subprocess.Popen(command, cwd=home, env=env, stdin=subprocess.DEVNULL,
                     stdout=log, stderr=log, creationflags=subprocess.CREATE_NO_WINDOW)

model = home / ".pilot/llama/llama-server.exe"
weights = home / ".models/qwen15.gguf"
if model.exists() and weights.exists():
    start([str(model), "-m", str(weights), "--host", "127.0.0.1", "--port", "18182",
           "-t", "3", "-c", "3072", "-np", "1", "--no-webui", "--no-slots",
           "--offline", "--log-disable"], 18182)
else:
    env.pop("AEGIS_LLM", None)
start([sys.executable, "-m", "backend.local"], 60638)
for _ in range(30):
    try:
        connection = http.client.HTTPConnection("127.0.0.1", 60638, timeout=3)
        connection.request("GET", "/")
        if b"AegisQA" in connection.getresponse().read():
            print("AegisQA ready at http://localhost:60638/")
            break
    except OSError:
        pass
    time.sleep(0.5)
else:
    raise SystemExit("Portal failed to start. Check .pilot/start-60638.log")
