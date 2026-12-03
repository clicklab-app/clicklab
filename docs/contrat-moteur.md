# Contrat du moteur ClickLab

Version 1.0, 03/12/2026.

Le moteur est un module Python (`backend/moteur/`) importé par l'API FastAPI. Il crée et supprime les labs sur le cluster Kubernetes. L'API gère la logique métier (durée du TP, prolongation, comptes utilisateurs) et appelle le moteur pour les opérations sur le cluster.

## Fonctions

### creer_lab(etudiant_id: str, modele: str) -> dict

Crée un lab complet : namespace Kubernetes, pod avec le terminal, service, route d'accès.

Paramètres :
- `etudiant_id` : identifiant de l'étudiant (fourni par l'API).
- `modele` : identifiant du modèle de lab (exemple : `"linux-base"`).

Retour :
```json
{
    "lab_id": "a1b2c3d4",
    "chemin": "/lab/a1b2c3d4/"
}
```

Exceptions :
- `ModeleInconnuError` : le modèle demandé n'existe pas.
- `ClusterPleinError` : le cluster n'a plus assez de ressources (CPU ou mémoire).
- `LimiteLabsError` : l'étudiant a déjà atteint le nombre maximum de labs en cours.

### supprimer_lab(lab_id: str) -> None

Supprime le lab et toutes ses ressources (namespace, pod, service, route). Si le lab n'existe pas, lève `LabIntrouvableError`.

### obtenir_lab(lab_id: str) -> dict

Renvoie les informations d'un lab.

Retour :
```json
{
    "lab_id": "a1b2c3d4",
    "chemin": "/lab/a1b2c3d4/",
    "etudiant_id": "jean.dupont",
    "modele": "linux-base",
    "etat": "actif",
    "cree_a": "2026-12-03T14:30:00Z"
}
```

Les états possibles :
- `creation` : le lab démarre (le pod n'est pas encore prêt).
- `actif` : le lab tourne, l'étudiant peut l'utiliser.
- `erreur` : le pod a planté ou ne démarre pas.

Exception : `LabIntrouvableError` si le lab n'existe pas.

### lister_labs(etudiant_id: str) -> list[dict]

Renvoie la liste des labs en cours d'un étudiant. Chaque élément a le même format que le retour de `obtenir_lab`. Renvoie une liste vide si l'étudiant n'a aucun lab.

### lister_modeles() -> list[dict]

Renvoie la liste des modèles de labs disponibles.

Retour :
```json
[
    {
        "id": "linux-base",
        "nom": "Linux de base",
        "description": "Terminal Bash"
    }
]
```

## Exceptions

Toutes les exceptions héritent de `MoteurError` (défini dans `backend/moteur/exceptions.py`).

| Exception | Quand |
| --- | --- |
| ModeleInconnuError | Le modèle demandé n'existe pas dans la liste |
| ClusterPleinError | Plus assez de CPU ou de mémoire sur le cluster |
| LimiteLabsError | L'étudiant a trop de labs en cours (limite par défaut : 2) |
| LabIntrouvableError | Le lab demandé n'existe pas ou a été supprimé |

## Ce qui est hors du moteur (géré par l'API)

- La durée du TP et la suppression automatique à la fin du créneau : l'API programme un minuteur et appelle `supprimer_lab` quand le temps est écoulé.
- La prolongation d'un lab par le formateur : l'API repousse son minuteur.
- Les comptes, l'authentification et les droits (étudiant, formateur).

## Pour plus tard (hors v1)

- `reinitialiser_lab(lab_id)` : remettre un lab à zéro sans le supprimer.
- Pause et reprise d'un lab (geler le conteneur).
- Métriques d'utilisation (CPU, mémoire) par lab.
