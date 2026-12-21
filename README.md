# IA locale sur RTX 3060

Lanceur Windows pour discuter en français et analyser des images avec trois variantes communautaires de Qwen. Le menu utilise llama.cpp pour les modèles 8B et 9B, et Strata pour répartir Qwen4 35B entre la carte graphique et la mémoire système.

## Installer après le clonage

1. Sur Windows 10 ou 11 x64, vérifie que le [pilote NVIDIA](https://www.nvidia.com/fr-fr/drivers/) est installé et à jour. Prévois une connexion Internet et **60 Go libres sur un SSD**. Choisis un chemin court et accessible en écriture, par exemple `D:\IA\ia-locale-rtx-3060`.
2. Dans le dossier cloné, double-clique sur **Installer IA.cmd**. Laisse la fenêtre ouverte jusqu’au message de fin. Si Windows demande l’autorisation d’installer le redistribuable Visual C++ de Microsoft, vérifie le nom de l’éditeur.
3. Double-clique sur **Lancer IA.cmd** et choisis le modèle. Le navigateur ouvre l’interface locale. Le choix **7** affiche le matériel et les réglages prévus sans charger de modèle.

Git télécharge les scripts lors du clonage. L’installation démarre uniquement quand tu lances le fichier de commande. Les modèles et les moteurs restent hors du dépôt.

### Choisir un autre disque

Par défaut, les modèles vont dans `models\` à la racine du dépôt. Si l’ancienne installation 9B est détectée dans `E:\LocalAI-Lab\models`, ce dossier est réutilisé. Pour choisir un autre emplacement, lance cette commande PowerShell **à la place du double-clic** depuis le dépôt.

```powershell
.\Installer IA.cmd -ModelDir "D:\IA\modeles"
```

Le choix est enregistré dans `install\models.txt`. Prévois environ 50 Go libres pour les modèles et leur conversion, et 10 Go pour les programmes dans le dépôt. Utilise un disque local compatible avec des fichiers de plus de 4 Go. Choisir un autre dossier ultérieurement ne déplace pas les anciens fichiers.

### Ce que fait le script

- Détecte le GPU et le pilote avec `nvidia-smi`. Cible testée sur RTX 3060 12 Go avec 64 Go de RAM. Le script sélectionne CUDA 13.5 à partir du pilote 580 et CUDA 12.4 pour les pilotes 551.61 à 579. Les autres configurations peuvent nécessiter un pilote plus récent.
- Vérifie l’espace libre, les ports 8091 et 8092, puis le [redistribuable Microsoft Visual C++ x64](https://learn.microsoft.com/fr-fr/cpp/windows/latest-supported-vc-redist?view=msvc-170). Si nécessaire, il vérifie la signature de Microsoft avant de lancer son installation.
- Extrait [llama.cpp b13368](https://github.com/ggml-org/llama.cpp/releases/tag/b13368), les bibliothèques CUDA et [Strata Terminal](https://github.com/Niko1221/Strata/releases/tag/v0.2.36) avec son Python portable. Aucun Python système, Ollama ou CUDA Toolkit à installer séparément.
- Télécharge les trois variantes à refus réduits, leurs modules vision et la table PLE de Qwen4. Les versions, les tailles et les empreintes SHA-256 sont dans [downloads.json](downloads.json).
- Laisse Strata installer le moteur Qwen4 depuis son catalogue signé, préparer le profil **Qwen4-3060-UC**, charger le modèle localement sur le port 8092, puis vérifie son identifiant et arrête le serveur.

### Reprise et dépannage

Si le transfert s’interrompt, relance la même commande. Les fichiers complets sont vérifiés et les fichiers `.part` permettent de reprendre le transfert si le serveur le prend en charge. Les fichiers incorrects conservés sous un nom contenant `.invalide-` peuvent occuper de la place. Arrête les serveurs avant de réinstaller. Après un déplacement du dépôt, relance l’installateur avec le bon `-ModelDir` pour reconstruire les chemins du profil.

Pour contrôler les téléchargements conservés, CUDA et le plan de lancement de Strata sans lancer de modèle, utilise `.\Installer IA.cmd -CheckOnly`. Le pilote graphique reste géré par Windows ou NVIDIA.

## Réglages automatiques

L’installation et chaque lancement relisent le nom du GPU NVIDIA, la VRAM totale et libre, la RAM totale et disponible ainsi que le nombre de cœurs physiques. En présence de plusieurs cartes NVIDIA, le lanceur privilégie celle qui offre le plus de VRAM libre. Il vise une seule discussion locale. Un jeu ou un autre modèle ouvert peut donc changer les réglages du prochain démarrage.

- Les choix **1 et 2** adaptent le contexte, les lots de traitement et le nombre de threads. llama.cpp ajuste les couches en fonction de la mémoire, avec une marge cible de 1 024 Mio. La vision passe au processeur si la carte manque de place.
- Les choix **5 et 6** limitent le nombre de couches sur la carte pour en laisser davantage à d’autres logiciels. Ils utilisent plus de RAM et sont généralement plus lents.
- Le choix **3** adapte le contexte, le traitement de la demande, le cache des conversations et le placement de la vision. Strata détermine combien d’experts du modèle peuvent rester en VRAM. La [documentation des réglages](LISEZ-MOI.md) détaille les compromis.

Les réglages sont des estimations pour les trois fichiers du dépôt. Ils ne changent pas en cours de discussion. En cas de manque de mémoire, fermer les applications gourmandes puis relancer le modèle. La détection repose sur NVIDIA et Windows x64.

## Menu

| Choix | Modèle | Interface |
|---|---|---|
| 1 ou 5 | Qwen3.5 9B Huihui Abliterated | [llama.cpp](http://127.0.0.1:8091/) |
| 2 ou 6 | Qwen3-VL 8B Instruct Uncensored | [llama.cpp](http://127.0.0.1:8091/) |
| 3 | Qwen4 35B A3B Compact Uncensored | [Strata](http://127.0.0.1:8092/) |

Les choix 5 et 6 libèrent une partie de la VRAM en utilisant le processeur et la RAM. Le choix 4 arrête Strata. Lancer un seul modèle à la fois.

## Tests de llama.cpp

Les tests de sélection des réglages fonctionnent sans GPU et sans poids de modèles avec `python test_hardware.py` (Python 3.10 ou plus récent).

Une fois Strata arrêté, lancer ces deux tests depuis PowerShell. Chacun démarre son modèle, vérifie le texte et la vision, mesure le débit puis arrête le serveur.

```powershell
.\Strata\python\python.exe -I -X utf8 local.py 9b --test
.\Strata\python\python.exe -I -X utf8 local.py 8b --test
```
