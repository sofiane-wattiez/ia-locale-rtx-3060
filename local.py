"""Lanceur Windows des deux Qwen. Utilise le Python portable de Strata."""
from pathlib import Path
import argparse
import base64
import gzip
import io
import json
import os
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
import webbrowser

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))  # Le menu démarre Python avec -I.
from hardware import describe, detect, llama_plan, show_llama

CONFIG = ROOT / "install" / "models.txt"
LEGACY = Path(r"E:\LocalAI-Lab\models")
if CONFIG.is_file():
    MODEL_ROOT = Path(CONFIG.read_text(encoding="utf-8-sig").strip())
elif (LEGACY / "Qwen-3060").is_dir():
    MODEL_ROOT = LEGACY
else:
    MODEL_ROOT = ROOT / "models"
MODELS = MODEL_ROOT / "Qwen-3060"
NAMES = {"9b": "Huihui-Qwen3.5-9B-abliterated", "8b": "Qwen3-VL-8B-Instruct-Uncensored"}
PORT = 8091
URL = f"http://127.0.0.1:{PORT}"
HTTP = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def request(route, payload=None, timeout=3):
    data = json.dumps(payload).encode() if payload is not None else None
    headers = {"Accept-Encoding": "gzip"}
    if data is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(URL + route, data, headers)
    with HTTP.open(req, timeout=timeout) as response:
        body = response.read()
        return gzip.decompress(body) if response.headers.get("Content-Encoding") == "gzip" else body


def test_model(name):
    from PIL import Image
    assert b"html" in request("/")[:1000].lower(), "Interface web inaccessible"
    assert json.loads(request("/v1/models"))["data"][0]["id"] == name
    buf = io.BytesIO()
    Image.new("RGB", (448, 448), (0, 0, 255)).save(buf, "PNG")
    uri = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()
    for kind, content, expected in [
        ("texte", "Calcule 17 + 25. Donne seulement le nombre en chiffres.", "42"),
        ("vision", [{"type": "image_url", "image_url": {"url": uri}},
                    {"type": "text", "text": "Quelle est la couleur dominante ? Un seul mot en français."}], "bleu"),
        ("débit", "En français, raconte une longue histoire sur une étoile de mer.", None),
    ]:
        result = json.loads(request("/v1/chat/completions", {
            "model": name, "messages": [{"role": "user", "content": content}],
            "temperature": 0, "max_tokens": 64 if not expected else 32, "stream": False
        }, timeout=180))
        answer = result["choices"][0]["message"]["content"] or ""
        print(kind, repr(answer[:90]), result.get("timings", {}).get("predicted_per_second"), flush=True)
        if expected and expected not in answer.lower():
            raise RuntimeError(f"Réponse inattendue au test {kind} : {answer!r}")


def run(opts):
    with socket.socket() as check:
        check.settimeout(0.5)
        if check.connect_ex(("127.0.0.1", 8092)) == 0:
            raise RuntimeError("Port 8092 occupé. Si Qwen4 tourne encore, arrête-le avec le choix 4.")
    name = NAMES[opts.model]
    weights = MODELS / (name + ".Q5_K_M.gguf")
    projector = MODELS / (name + ".mmproj-f16.gguf")
    exe = ROOT / "llama" / "llama-server.exe"
    for path in (weights, projector, exe):
        if not path.is_file():
            raise RuntimeError(f"Fichier manquant : {path}")
    with socket.socket() as sock:
        try:
            sock.bind(("127.0.0.1", PORT))
        except OSError:
            raise RuntimeError(f"Port {PORT} occupé. Ferme l'autre lanceur avant de changer de modèle.")
    folder = ROOT / "journaux"
    folder.mkdir(exist_ok=True)
    pc = detect()
    describe(pc)
    plan = llama_plan(pc, opts.model, opts.ram)
    show_llama(name, plan)
    mode = "mixte" if opts.ram else "auto"
    log = folder / f"{opts.model}-{mode}.log"
    args = [str(exe), "-m", str(weights), "--mmproj", str(projector), "--alias", name,
            "--host", "127.0.0.1", "--port", str(PORT), "--offline", "--no-agent",
            "--no-ui-mcp-proxy", "--cors-origins", "localhost",
            "-np", "1", "-fa", "on", "--reasoning", "off", *plan.arguments()]
    print(f"{name} | {mode} | Chargement…\nJournal : {log}", flush=True)
    with log.open("w", encoding="utf-8") as out:
        env = dict(os.environ, CUDA_VISIBLE_DEVICES=pc.gpu.uuid)
        proc = subprocess.Popen(args, cwd=exe.parent, env=env, stdout=out, stderr=subprocess.STDOUT)
        try:
            deadline = time.monotonic() + 180
            while proc.poll() is None and time.monotonic() < deadline:
                try:
                    if json.loads(request("/health")).get("status") == "ok":
                        break
                except (OSError, ValueError):
                    pass
                time.sleep(0.5)
            else:
                raise RuntimeError(f"Échec du chargement. Essaie le mode mixte. Voir {log}")
            print(f"Prêt sur {URL} | API : {URL}/v1", flush=True)
            if opts.test:
                test_model(name)
            else:
                webbrowser.open(URL)
                print("Garde cette fenêtre ouverte. Appuie sur Entrée ici pour arrêter le modèle.")
                input()
        finally:
            if proc.poll() is None:
                proc.terminate()
                proc.wait(timeout=15)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("model", choices=NAMES)
    parser.add_argument("--ram", action="store_true")
    parser.add_argument("--test", action="store_true")
    try:
        run(parser.parse_args())
    except KeyboardInterrupt:
        pass
    except urllib.error.HTTPError as error:
        raise SystemExit(f"{error.url} {error} {error.read()[:500]}")
    except (OSError, RuntimeError) as error:
        raise SystemExit(str(error))
