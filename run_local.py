"""Run the loopback demo with an installed Ollama model and a private local DB."""

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import time
from urllib.error import URLError
from urllib.request import Request, urlopen

ORIGIN = "http://127.0.0.1:11434"


def available():
    try:
        with urlopen(ORIGIN + "/api/tags", timeout=2) as response:
            return {model["name"] for model in json.load(response)["models"]}
    except (OSError, URLError):
        return None


def launch():
    program = shutil.which("ollama")
    if not program and os.name == "nt":
        program = Path(os.environ["LOCALAPPDATA"]) / "Programs/Ollama/ollama.exe"
    if not program or not Path(program).is_file():
        raise SystemExit("Start Ollama first, or run python server.py for scorecard mode.")
    return subprocess.Popen([program, "serve"], env=dict(
        os.environ, OLLAMA_HOST="127.0.0.1:11434", OLLAMA_NO_CLOUD="1"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", default="qwen2.5:1.5b")
    parser.add_argument("--port", type=int, default=8090)
    args = parser.parse_args()
    os.chdir(Path(__file__).resolve().parent)
    process = None
    try:
        models = available()
        if models is None:
            process = launch()
            for _ in range(40):
                time.sleep(.25)
                models = available()
                if models is not None:
                    break
        if models is None:
            raise SystemExit("Could not reach the local Ollama service.")
        if args.model not in models or args.model.endswith("-cloud") or ":cloud" in args.model:
            raise SystemExit("Choose an installed local Ollama model with --model.")
        print("Warming up", args.model, flush=True)
        request = Request(ORIGIN + "/api/generate", json.dumps({
            "model": args.model, "stream": False, "keep_alive": "10m"
        }).encode(), headers={"Content-Type": "application/json"})
        with urlopen(request, timeout=90) as response:
            json.load(response)
        os.environ.update(HOST="127.0.0.1", PORT=str(args.port), DB="krikbuzz.db",
                          LLM_URL=ORIGIN + "/v1/chat/completions", LLM_KEY="ollama",
                          LLM_MODEL=args.model, PRIMARY_URL="", REDIS_URL="")
        from server import app, web
        web.run_app(app, host="127.0.0.1", port=args.port)
    finally:
        if process is not None and process.poll() is None:
            process.terminate()
            process.wait(timeout=10)


if __name__ == "__main__":
    main()
