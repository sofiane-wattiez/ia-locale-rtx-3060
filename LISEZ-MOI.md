# IA locale sur RTX 3060

Double-clique sur **Lancer IA.cmd** et tape le numéro voulu. Une page de discussion s’ouvre dans le navigateur. Garde la fenêtre de commande ouverte. Pour changer de modèle, reviens dans cette fenêtre et appuie sur **Entrée** pour libérer la mémoire avant de faire un autre choix.

| Choix | Modèle | Moteur | Utilisation |
|---|---|---|---|
| 1 | Qwen3.5 9B Huihui Abliterated | llama.cpp CUDA | Discussion, rédaction, analyse d’images |
| 2 | Qwen3-VL 8B Instruct Uncensored | llama.cpp CUDA | Photos, captures d’écran, documents en image |
| 3 | Qwen4 35B A3B Compact Uncensored | Strata CUDA | Modèle plus grand avec une partie des données en RAM |
| 4 | Arrêt du profil Qwen4 | Strata | Si tu as fermé la fenêtre avant d’arrêter le serveur |
| 5 et 6 | Les modèles 1 et 2 en mode mixte | llama.cpp CUDA et CPU | Pour laisser plus de mémoire graphique à un autre programme |
| 7 | Diagnostic | Sans chargement | Consulter la RAM, la VRAM et les réglages prévus |

## Utilisation

- **Texte et image** — joins ton image dans la discussion et pose ta question. Pour un texte très petit, recadre la zone à lire.
- **Un seul modèle à la fois** — fermer l’onglet du navigateur laisse le serveur actif. La commande d’arrêt se trouve dans le lanceur.
- **Accès local** — en cas de problème avec l’ouverture du navigateur, utilise [le chat des choix 1, 2, 5 ou 6](http://127.0.0.1:8091/) ou [le chat Strata](http://127.0.0.1:8092/) après le démarrage. Pour une application compatible OpenAI, ajoute `/v1` à l’adresse, sans double barre. Les modèles disponibles sont listés sur `/v1/models`.
- **Confidentialité** — les serveurs écoutent uniquement sur ce PC. Évite d’activer des outils distants si tu veux garder les échanges en local. L’historique peut rester dans le navigateur.
- **Versions communautaires** — les auteurs ont modifié les modèles pour réduire les refus. Certains refus restent possibles. Vérifie les informations importantes et les commandes proposées par les modèles.

## Réglages et mesures

Le choix **7** indique les valeurs estimées à cet instant. Pour une mesure représentative, arrête le modèle précédent. Le lanceur recalcule les réglages lorsque tu choisis un modèle. Il utilise jusqu’à 12 cœurs physiques pour llama.cpp et conserve le raisonnement explicite désactivé.

Les choix **1 et 2** utilisent un contexte de 4 096 à 65 536 jetons. Qwen3-VL consomme davantage de VRAM par jeton que Qwen3.5. Le lanceur réduit le contexte avant de déplacer le calcul vers le processeur. Les choix **5 et 6** confient au maximum deux tiers des couches au GPU et utilisent la vision sur processeur. Avec moins de 8 Gio de RAM disponibles, le contexte des deux modèles est plafonné à 8 192 jetons.

Pour **Qwen4**, la capacité de conversation et le nombre de jetons traités par lot dépendent des deux mémoires. Le lanceur applique la première ligne compatible avec les ressources disponibles.

| VRAM libre | RAM disponible | Contexte | Lot de lecture |
|---|---|---:|---:|
| Au moins 15 Gio | Au moins 24 Gio | 65 536 | 4 096 |
| Au moins 9 Gio | Au moins 16 Gio | 32 768 | 4 096 |
| Au moins 7 Gio | Au moins 12 Gio | 16 384 | 2 048 |
| Autres cas | Autres cas | 8 192 | 1 024 |

La vision est demandée sur le GPU à partir de 15 Gio de VRAM libres. Le cache des conversations précédentes est désactivé sous 16 Gio de RAM disponibles, limité à 1 Gio à partir de 16 Gio et à 4 Gio à partir de 28 Gio. Sous 6 Gio de VRAM libres ou 12 Gio de RAM disponibles, le lanceur signale un risque de lenteur ou d’échec du chargement. Ces seuils sont des estimations.

Strata place automatiquement les experts de Qwen4 entre VRAM et RAM. La table PLE Q4 reste sur le SSD. Sur le PC de référence, trois générations de 128 jetons ont donné une médiane de 39,9 jetons/s en lecture directe et de 36,5 jetons/s avec la table verrouillée en RAM. La lecture directe a aussi évité de réserver 10,7 Gio de RAM supplémentaires. Ces résultats dépendent du disque et de la charge du PC.

### Mesures de référence sur la RTX 3060

Les mesures suivantes ont été réalisées avant l’ajout de la détection automatique, sur une RTX 3060 de 12 Go avec 64 Go de RAM et un Ryzen 5 5600X. Le contexte des modèles 9B et 8B était fixé à 8 192 jetons, avec 22 couches sur la carte en mode mixte.

| Test de génération de 64 jetons en français | GPU | Mixte |
|---|---:|---:|
| Qwen3.5 9B Q5_K_M | 48,1 jetons/s | 11,5 jetons/s |
| Qwen3-VL 8B Q5_K_M | 51,8 jetons/s | 10,8 jetons/s |

Le choix 3 utilise le profil **Qwen4-3060-UC** avec un contexte de 32 768 jetons, la vision et le partage automatique entre VRAM et RAM. Strata a mesuré **39,8 jetons/s** sur le même essai. Son journal indique 5,38 Gio de cache sur la carte et 4,61 Gio de RAM réservés aux experts du modèle. La VRAM totale utilisée pendant le test, bureau Windows compris, était d’environ 10,4 Gio.

Ces mesures ponctuelles excluent le chargement et le traitement de la demande. Les cinq configurations ont répondu 42 à la question « 17 + 25 » et identifié le bleu d’une image synthétique. Le débit varie avec la longueur de la discussion et les autres programmes ouverts.

## Fichiers

L’ensemble des modèles et des données préparées occupe environ 44,7 Go. Après une [installation automatique](README.md), le fichier `install\models.txt` indique le dossier des modèles. Les deux chemins ci-dessous sont relatifs à ce dossier, ou à `E:\LocalAI-Lab\models` sur le PC d’origine.

- Modèles 9B et 8B et projecteurs vision F16 dans `Qwen-3060`.
- Qwen4, sa table PLE Q4 et ses fichiers de travail dans `Strata\Qwen4-Compact-Uncensored`. Conserve aussi les fichiers convertis par Strata.
- Les dossiers **llama**, **Strata**, **Strata-components** et **install** font partie de l’installation. Le lanceur utilise Python 3.12 livré avec Strata. Aucun changement de Python système ou d’Ollama n’est requis.
- **journaux** contient les traces de démarrage et les mesures de llama.cpp. **Installateurs** regroupe les téléchargements d’installation. L’interface de bureau Strata est facultative. Le menu utilise la version Terminal et le navigateur.

## Provenance

Les modèles 9B et 8B sont des fichiers GGUF de [Huihui Qwen3.5 Abliterated](https://huggingface.co/mradermacher/Huihui-Qwen3.5-9B-abliterated-GGUF) et [Qwen3-VL Instruct Uncensored](https://huggingface.co/mradermacher/Qwen3-VL-8B-Instruct-Uncensored-GGUF). Ces deux architectures sont refusées par le moteur natif de cette version de Strata. Leurs modes GPU et mixte fonctionnent avec [llama.cpp b13368](https://github.com/ggml-org/llama.cpp/releases/tag/b13368).

[Qwen4 Compact Uncensored de ddolyniuk](https://huggingface.co/ddolyniuk/Qwen4-35B-A3B-Compact-Uncensored-Strata) utilise les [modules officiels Qwen4](https://huggingface.co/strata-engine/Qwen4-35B-A3B-Strata) et [Strata](https://github.com/Niko1221/Strata/releases/tag/v0.2.36). Les fichiers de poids ont été vérifiés avec les empreintes SHA-256 publiées.
