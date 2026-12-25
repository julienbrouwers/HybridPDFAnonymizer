# Anonymisation locale de factures PDF (Regex + Ollama)

Par [Julien Brouwers](https://julienbrouwers.fr), consultant IA & Produit. Article : [L'hybride en pratique pour anonymiser ses factures PDF](https://www.linkedin.com/pulse/llm-local-cloud-lhybride-en-pratique-pour-anonymiser-ses-brouwers-tib3f/).

Dépôt minimaliste accompagnant l'article hors-série de la série *« LLM locaux : ce que je peux vraiment faire avec un PC »*.

Il montre comment extraire le texte d'une facture PDF en local, masquer les identifiants structurés par expressions régulières, extraire les entités restantes (noms, sociétés, adresses) avec un modèle local (`qwen3.5:4b` via Ollama), et conserver un coffre local pour désanonymiser la réponse au retour.

## Structure

- `anonymiser_facture.py` : script principal (extraction PDF, regex, routage par gabarits, appel Ollama JSON, garde-fous Python, test de réversibilité).
- `prompts/system_ner.txt` : consigne système d'extraction envoyée au modèle local.
- `prompts/learn_template.txt` : consigne système pour générer un gabarit JSON à partir d'une facture déjà anonymisée.
- `gabarits/` : dossier vide au départ, qui stocke vos gabarits validés pour traiter les factures suivantes en 100 % déterministe.
- `a_valider/` : dossier de brouillons où `--learn` enregistre les nouveaux gabarits générés avant relecture humaine.
- `test_gabarits.py` : boucle de test de non-régression (vérifie le routage, zéro fuite, zéro sur-masquage et `roundtrip = True`).
- `exemples/facture_marketplace_exemple.pdf` : facture PDF 2 pages entièrement fictive (noms, adresses et identifiants fictifs) pour tester le pipeline de bout en bout.
- `requirements.txt` : dépendances Python (`pymupdf`, `requests`).

## Prérequis

1. **Python 3.10+** et les dépendances :
   ```bash
   pip install -r requirements.txt
   ```
2. **Ollama installé et démarré en local** (port par défaut `http://127.0.0.1:11434`) :
   - Installer [Ollama](https://ollama.com/), lancer le service (`ollama serve` ou l'application de bureau), et télécharger le modèle :
     ```bash
     ollama pull qwen3.5:4b
     ```
   - *(Recommandé pour rester 100 % hors cloud : définir `OLLAMA_NO_CLOUD=1` avant de lancer `ollama serve`.)*
   - *(Optionnel : vous pouvez tester un autre modèle installé avec `--model <nom_du_modele>`.)*

## Lancer un test

Sur l'exemple fourni (et apprendre son gabarit automatiquement) :
```bash
python anonymiser_facture.py --learn
```

Relancer sur le même format après avoir déplacé le gabarit validé de `a_valider/` vers `gabarits/` (exécution 100 % déterministe en quelques millisecondes, sans appeler le LLM) :
```bash
python anonymiser_facture.py
```

Lancer la boucle de test de non-régression sur vos gabarits *(tant que `gabarits/` est vide au premier clone, il est normal que le test affiche `A_COMPLETER` jusqu'à ce que vous ayez validé votre premier gabarit)* :
```bash
python test_gabarits.py
```

Sur une de vos propres factures PDF (tout reste sur votre machine) :
```bash
python anonymiser_facture.py chemin/vers/ma_facture.pdf
```
