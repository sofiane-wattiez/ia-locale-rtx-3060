"""Réglages pour les trois modèles de downloads.json. Mémoire en Mio."""
import csv
from dataclasses import dataclass
import os
from pathlib import Path
import subprocess
import sys


@dataclass(frozen=True)
class GPU:
    index: int
    name: str
    uuid: str
    total: int
    free: int


@dataclass(frozen=True)
class Machine:
    gpu: GPU
    ram: int
    available: int
    cores: int
    multiple: bool = False


def select_gpu(output, visible=None):
    cards = []
    for row in csv.reader(output.splitlines(), skipinitialspace=True):
        if not row:
            continue
        try:
            index, name, uuid, total, free = row
            gpu = GPU(int(index), name, uuid, int(total), int(free))
        except ValueError:
            continue  # Certains pilotes renvoient N/A pour une carte indisponible.
        if gpu.total > 0 and 0 <= gpu.free <= gpu.total:
            cards.append(gpu)
    if visible is not None:
        allowed = {v.strip() for v in visible.split(",")}
        cards = [g for g in cards if g.uuid in allowed or str(g.index) in allowed]
    if not cards:
        raise RuntimeError("Aucune carte NVIDIA disponible avec une mesure de VRAM valide.")
    return max(cards, key=lambda g: (g.free, g.total)), len(cards) > 1


def detect():
    import psutil  # fourni avec le Python portable de Strata
    try:
        output = subprocess.check_output([
            "nvidia-smi.exe", "--query-gpu=index,name,uuid,memory.total,memory.free",
            "--format=csv,noheader,nounits"
        ], text=True, timeout=10)
    except (OSError, subprocess.SubprocessError) as exc:
        raise RuntimeError("Détection NVIDIA impossible. Vérifie le pilote et nvidia-smi.") from exc
    gpu, multiple = select_gpu(output, os.getenv("CUDA_VISIBLE_DEVICES"))
    mem = psutil.virtual_memory()
    cores = psutil.cpu_count(logical=False) or max(1, (os.cpu_count() or 2) // 2)
    return Machine(gpu, mem.total >> 20, mem.available >> 20, cores, multiple)


@dataclass(frozen=True)
class LlamaPlan:
    context: int
    threads: int
    layers: str
    vision_gpu: bool
    batch: int

    def arguments(self):
        args = ["-c", str(self.context), "-t", str(self.threads), "-ngl", self.layers,
                "--fit", "on", "--fit-target", "1024", "-b", str(self.batch),
                "-ub", str(min(self.batch, 512))]
        if not self.vision_gpu:
            args.append("--no-mmproj-offload")
        if self.layers == "0":
            args += ["--device", "none", "--no-kv-offload"]
        return args


def llama_plan(pc, model, mixed=False):
    # Poids Q5_K_M arrondis, projecteur F16 avec marge, KV F16 par 1024 jetons,
    # nombre de blocs. Les caches des deux architectures sont très différents.
    weights, vision, kv, blocks = {
        "9b": (6220, 1152, 32, 32),
        "8b": (5580, 1408, 144, 36),
    }[model]
    free = pc.gpu.free
    budget = max(0, free - 1024 - 512)  # marge Windows et buffers de calcul
    ram_low = pc.available < 8192
    vision_gpu = not mixed and budget >= weights + vision + 4 * kv
    if vision_gpu:
        budget -= vision
    # Privilégier les couches du modèle sur la carte avant d'agrandir le contexte.
    limit = 8 if mixed or ram_low else 64
    ctx_k = next((k for k in (64, 32, 16, 8) if k <= limit and
                  weights + k * kv <= budget), 4)
    if mixed and pc.available >= 8192:
        ctx_k = 8
    layers = "auto"  # llama.cpp calcule le placement réel à partir des tenseurs.
    if mixed or free < 2560:
        count = blocks * budget // (weights + kv * ctx_k)
        layers = str(min(count, blocks * 2 // 3))
    batch = 256 if ram_low or free < 6144 else 1024
    return LlamaPlan(ctx_k * 1024, min(pc.cores, 12), layers, vision_gpu, batch)


@dataclass(frozen=True)
class StrataPlan:
    context: int
    vision: str
    prefill: int
    cache: int

    def arguments(self, pc):
        args = ["--context", str(self.context), "--parallel", "1", "--kv", "int8",
                "--vision", self.vision, "--set", "expert-cache=auto",
                "--set", "ple-io=direct", "--set", f"prefill={self.prefill}",
                "--set", f"conversation-cache-mib={self.cache}"]
        if pc.multiple:
            args += ["--gpu", str(pc.gpu.index)]
        return args


def strata_plan(pc):
    vram, ram = pc.gpu.free, pc.available
    if vram >= 15 * 1024 and ram >= 24 * 1024:
        ctx, prefill = 65536, 4096
    elif vram >= 9 * 1024 and ram >= 16 * 1024:
        ctx, prefill = 32768, 4096
    elif vram >= 7 * 1024 and ram >= 12 * 1024:
        ctx, prefill = 16384, 2048
    else:
        ctx, prefill = 8192, 1024
    # Laisser la RAM aux experts et aux conversations. La table PLE Q4 seule
    # immobiliserait 10,7 Gio supplémentaires sans gain mesuré sur le SSD.
    cache = 4096 if ram >= 28 * 1024 else 1024 if ram >= 16 * 1024 else 0
    return StrataPlan(ctx, "gpu" if vram >= 15 * 1024 else "cpu", prefill, cache)


def describe(pc):
    g = pc.gpu
    print(f"{g.name} | VRAM libre {g.free/1024:.1f}/{g.total/1024:.1f} Gio | "
          f"RAM disponible {pc.available/1024:.1f}/{pc.ram/1024:.1f} Gio | "
          f"{pc.cores} cœurs physiques", flush=True)


def show_llama(label, plan):
    print(f"{label} | contexte {plan.context} | vision {'GPU' if plan.vision_gpu else 'CPU'}"
          f" | couches GPU {plan.layers} | {plan.threads} threads", flush=True)


def main(args):
    pc = detect()
    describe(pc)
    if not args:
        for key in ("9b", "8b"):
            show_llama(key.upper(), llama_plan(pc, key))
    plan = strata_plan(pc)
    print(f"Strata 35B | contexte {plan.context} | vision {plan.vision.upper()} | "
          f"experts GPU/RAM auto | lot {plan.prefill} | "
          f"cache des conversations {plan.cache} Mio", flush=True)
    if pc.gpu.free < 6144 or pc.available < 12288:
        print("Mémoire disponible faible pour Qwen4. Ferme les applications gourmandes avant de le lancer.", flush=True)
    if not args:
        return 0
    if args[0] != "strata":
        raise RuntimeError("Commande attendue : strata")
    # Transmettre les options comme arguments distincts, y compris les chemins avec espaces.
    entry = Path(__file__).resolve().parent / "Strata" / "strata.py"
    return subprocess.call([sys.executable, "-E", "-s", "-X", "utf8", str(entry),
                            "launch", *args[1:], *plan.arguments(pc)])


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except (OSError, RuntimeError) as error:
        sys.exit(str(error))
