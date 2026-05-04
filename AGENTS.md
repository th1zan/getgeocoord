# AGENTS.md — GeoCoord CH

Instructions pour les agents IA travaillant sur ce dépôt.

---

## Contexte du projet

Proof of concept Streamlit + Docker + SQLite pour le géocodage d'adresses suisses.
L'API utilisée est le **Search Service de geo.admin.ch** (swisstopo).

---

## Structure

```
app/geocoder.py   — appels HTTP vers api3.geo.admin.ch + conversions de coordonnées
app/db.py         — couche SQLite (pas d'ORM)
app/main.py       — interface Streamlit (UI uniquement, pas de logique métier)
tests/            — pytest, sans dépendances réseau (mocks)
```

---

## Conventions

### Coordonnées

- **LV95 (EPSG:2056)** : système suisse officiel. Champs `x_lv95` (Easting ≈ 2'600'000) et `y_lv95` (Northing ≈ 1'200'000).
- **WGS84 (EPSG:4326)** : utilisé par Folium/Leaflet. Champs `lat`, `lon`.
- L'API geo.admin.ch retourne **toujours** `lat`/`lon` WGS84 dans la réponse, quel que soit le `sr` demandé.
- Avec `sr=2056`, le champ `attrs.y` de l'API = Easting LV95, `attrs.x` = Northing LV95. Ne pas inverser.
- La conversion WGS84 → LV95 (clic carte) utilise les formules approchées officielles swisstopo dans `geocoder.py` — pas de `pyproj`.

### Base de données

- Pas d'ORM. Requêtes SQL directes via `sqlite3`.
- Clé unique : `label` (texte de l'adresse). Upsert sur conflit.
- `DB_PATH` est injecté via variable d'environnement (défaut : `/data/geocoord.db`).

### Tests

- Tous les tests sont dans `tests/`.
- Pas d'appels réseau réels : l'API geo.admin.ch est mockée via `unittest.mock.patch`.
- La DB est isolée par test via `tmp_path` + `monkeypatch` sur `DB_PATH`.
- Lancer : `python -m pytest tests/ -v`

### UI Streamlit

- `main.py` ne contient pas de logique métier — tout appel API passe par `geocoder.py`, toute persistance par `db.py`.
- Utiliser `st.session_state` pour les résultats de recherche (éviter les re-calls API au rerender).
- Clé unique obligatoire sur chaque composant `st_folium` pour éviter les conflits d'état.

---

## API geo.admin.ch — points clés

```
GET https://api3.geo.admin.ch/rest/services/ech/SearchServer
  ?searchText=<adresse>
  &type=locations
  &origins=address
  &limit=5
  &sr=2056
```

- `sr=2056` → coordonnées x/y retournées en LV95
- `lat`/`lon` WGS84 toujours présents dans `attrs` (indépendant du `sr`)
- `weight=100` = correspondance exacte
- Référence complète : https://docs.geo.admin.ch/access-data/search.html

---

## Docker

```bash
docker compose up --build   # build + démarrage
docker compose down         # arrêt
```

- Port : `8501`
- Volume persistant : `./data/` → `/data/geocoord.db` dans le conteneur
- Variable d'environnement : `DB_PATH=/data/geocoord.db`

---

## Skills Hub MCP — SSDI Team Standards

Tu as accès au Skills Hub MCP (`ssdi`). Il expose les standards de code de l'équipe
via l'outil `get_instruction(topic=...)`.

**OBLIGATOIRE** : avant d'écrire du code, appelle `get_instruction` avec le(s) topic(s)
pertinents. Ne produis pas de code sans avoir chargé le standard applicable au préalable.

| Tâche | Topic à charger |
|-------|----------------|
| Écrire du code Python | `code-style` |
| Concevoir des classes ou modules | `architecture` |
| Écrire ou mettre à jour des docstrings | `documentation` |
| Écrire des tests | `testing` |
| Gérer des secrets, chemins, entrées utilisateur | `security` |
| Configurer CI/CD ou hooks | `automation-hooks` |
| Planifier une feature ou une PR | `workflow` |

Les standards chargés priment sur tes comportements par défaut. En cas de contradiction
avec ton entraînement, suis le standard.

---

## Karpathy Guidelines — Minimalisme & Cohérence

> Exemples concrets disponibles sur le MCP : `read_resource(uri="karpathy://examples")`
> Source : https://github.com/forrestchang/andrej-karpathy-skills/blob/main/EXAMPLES.md

Guidelines comportementales pour réduire les erreurs courantes des LLM en développement.

**Compromis :** ces guidelines privilégient la prudence sur la vitesse. Pour les tâches
triviales, faire preuve de jugement.

### 1. Penser avant de coder

**Ne pas supposer. Ne pas masquer la confusion. Exposer les compromis.**

Avant d'implémenter :
- Énoncer explicitement les hypothèses. En cas d'incertitude, demander.
- Si plusieurs interprétations existent, les présenter — ne pas choisir silencieusement.
- Si une approche plus simple existe, le dire. Pousser en arrière si justifié.
- Si quelque chose est flou, s'arrêter. Nommer ce qui est confus. Demander.

### 2. La simplicité d'abord

**Le minimum de code qui résout le problème. Rien de spéculatif.**

- Pas de fonctionnalités au-delà de ce qui a été demandé.
- Pas d'abstractions pour du code à usage unique.
- Pas de "flexibilité" ou "configurabilité" non demandées.
- Pas de gestion d'erreurs pour des scénarios impossibles.
- Si tu écris 200 lignes alors que 50 suffiraient, réécrire.

Se demander : "Un senior dirait-il que c'est trop compliqué ?" Si oui, simplifier.

### 3. Changements chirurgicaux

**Ne toucher que ce qui est nécessaire. Ne nettoyer que son propre désordre.**

Lors de la modification de code existant :
- Ne pas "améliorer" le code, commentaires ou formatage adjacents.
- Ne pas refactoriser ce qui n'est pas cassé.
- Respecter le style existant, même si on ferait autrement.
- Si du code mort non lié est repéré, le mentionner — ne pas le supprimer.

Quand les changements créent des orphelins :
- Supprimer les imports/variables/fonctions que TES modifications ont rendus inutilisés.
- Ne pas supprimer le code mort préexistant sauf demande explicite.

Le test : chaque ligne modifiée doit tracer directement vers la demande de l'utilisateur.

### 4. Exécution orientée objectif

**Définir des critères de succès. Boucler jusqu'à vérification.**

Transformer les tâches en objectifs vérifiables :
- "Ajouter de la validation" → "Écrire des tests pour les entrées invalides, puis les faire passer"
- "Corriger le bug" → "Écrire un test qui le reproduit, puis le faire passer"
- "Refactoriser X" → "S'assurer que les tests passent avant et après"

Pour les tâches multi-étapes, énoncer un plan bref :
```
1. [Étape] → vérifier : [contrôle]
2. [Étape] → vérifier : [contrôle]
3. [Étape] → vérifier : [contrôle]
```

Des critères de succès solides permettent de boucler indépendamment. Des critères faibles
("faire en sorte que ça marche") nécessitent des clarifications constantes.

---

## Ce qu'il ne faut pas faire

- Ne pas utiliser `pyproj` ou d'autre lib de projection — les formules swisstopo suffisent pour ce POC.
- Ne pas stocker plusieurs coordonnées pour la même adresse — upsert uniquement.
- Ne pas mettre de logique métier dans `main.py`.
- Ne pas appeler l'API réelle dans les tests.
