# IA locale sur RTX 3060

Lanceur Windows pour discuter en français et analyser des images avec trois variantes communautaires de Qwen. Le menu utilise llama.cpp pour les modèles 8B et 9B, et Strata pour répartir Qwen4 35B entre la carte graphique et la mémoire système.

**Sur le PC déjà configuré**, double-cliquer sur `Lancer IA.cmd` puis choisir un modèle. Voir le [guide d’utilisation et les mesures de débit](LISEZ-MOI.md).

| Choix | Modèle | Interface |
|---|---|---|
| 1 ou 5 | Qwen3.5 9B Huihui Abliterated | [llama.cpp](http://127.0.0.1:8091/) |
| 2 ou 6 | Qwen3-VL 8B Instruct Uncensored | [llama.cpp](http://127.0.0.1:8091/) |
| 3 | Qwen4 35B A3B Compact Uncensored | [Strata](http://127.0.0.1:8092/) |

Les choix 5 et 6 libèrent une partie de la VRAM en utilisant le processeur et la RAM. Le choix 4 arrête Strata. Lancer un seul modèle à la fois.

## Reconstituer l’installation après un clonage

Le dépôt contient les lanceurs et la documentation. Les moteurs, les poids, les journaux et les profils propres au PC restent hors de Git. La configuration testée utilise Windows x64, une RTX 3060 de 12 Go, un pilote compatible CUDA 13.5 et 64 Go de RAM. Prévoir environ 45 Go sur E: pour les modèles préparés et plusieurs Go supplémentaires pour les moteurs.

### 1. Moteurs portables

Depuis la racine du dépôt, préparer les dossiers suivants en extrayant les archives indiquées.

- Dans `llama\`, extraire ensemble `llama-b13368-bin-win-cuda-13.5-x64.zip` et `cudart-llama-bin-win-cuda-13.5-x64.zip` de [llama.cpp b13368](https://github.com/ggml-org/llama.cpp/releases/tag/b13368). Vérifier que `llama\llama-server.exe` existe.
- Dans `Strata\`, extraire `strata-control-0.1.87-windows-x86_64.zip` de [Strata v0.2.36](https://github.com/Niko1221/Strata/releases/tag/v0.2.36). Vérifier que `Strata\bin\strata.cmd` et `Strata\python\python.exe` existent. Ce Python sert aussi aux modèles 8B et 9B.

### 2. Modèles llama.cpp

Dans chacun des dépôts [Qwen3.5 9B](https://huggingface.co/mradermacher/Huihui-Qwen3.5-9B-abliterated-GGUF/tree/419ca34f424adbd9276c09e0271cb6b718e8da1d) et [Qwen3-VL 8B](https://huggingface.co/mradermacher/Qwen3-VL-8B-Instruct-Uncensored-GGUF/tree/771c793d51a6a218bb140250b48384be4a1e0a94), télécharger les deux fichiers se terminant par `.Q5_K_M.gguf` et `.mmproj-f16.gguf`. Les placer sans les renommer dans `E:\LocalAI-Lab\models\Qwen-3060\`.

### 3. Modèle Strata

Dans `E:\LocalAI-Lab\models\Strata\Qwen4-Compact-Uncensored\`, placer les fichiers suivants en conservant le sous-dossier `tokenizer\`.

- [Poids Compact Uncensored](https://huggingface.co/ddolyniuk/Qwen4-35B-A3B-Compact-Uncensored-Strata/tree/c55901a70bbfc00148d1945b0a809f8fa07b4da8) — `Qwen4-35B-A3B-Compact-Uncensored.strata`.
- [Modules officiels](https://huggingface.co/strata-engine/Qwen4-35B-A3B-Strata/tree/7075570aadec5c33168c9295521d032bc2b83c48) — `Qwen4-35B-A3B-PLE-Q4.gguf`, `Qwen4-35B-A3B-Vision.strata` et le contenu du dossier `tokenizer`.

Dans PowerShell à la racine du dépôt, exécuter une fois ces commandes pour télécharger le moteur adapté, préparer les fichiers, créer le profil local et tester le démarrage.

```powershell
$env:STRATA_COMPONENTS_DIR = "$PWD\Strata-components"
$env:STRATA_DATA_DIR = 'E:\LocalAI-Lab\models\Strata'
$model = "$env:STRATA_DATA_DIR\Qwen4-Compact-Uncensored\Qwen4-35B-A3B-Compact-Uncensored.strata"
.\Strata\bin\strata.cmd launch --model-path "$model" --custom-label Qwen4-Compact-Uncensored --data-dir "$env:STRATA_DATA_DIR" --context 32k --port 8092 --parallel 1 --ple q4 --access local --mtp off --effort off --vision cpu --save-preset Qwen4-3060-UC --no-tui
```

Ouvrir [Strata](http://127.0.0.1:8092/) puis arrêter le serveur avec le choix 4 du menu. Si le lecteur E: est absent, adapter les chemins dans `local.py`, `Lancer IA.cmd` et la commande de création du profil.

### 4. Tests de llama.cpp

Une fois Strata arrêté, lancer ces deux tests depuis PowerShell. Chacun démarre son modèle, vérifie le texte et la vision, mesure le débit puis arrête le serveur.

```powershell
.\Strata\python\python.exe -I -X utf8 local.py 9b --test
.\Strata\python\python.exe -I -X utf8 local.py 8b --test
```
