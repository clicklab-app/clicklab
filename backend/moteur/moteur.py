import uuid
from datetime import datetime, timezone

from kubernetes import client, config
from kubernetes.client.exceptions import ApiException

from .exceptions import (
    ModeleInconnuError,
    ClusterPleinError,
    LimiteLabsError,
    LabIntrouvableError,
)

# --- Configuration ---
# En local (k3s sur ton PC) : load_kube_config()
# En production (dans le cluster) : load_incluster_config()
config.load_kube_config()

core = client.CoreV1Api()
net = client.NetworkingV1Api()

# Image provisoire, le M1 labs fournira la vraie image plus tard
MODELES = {
    "linux-base": {
        "id": "linux-base",
        "nom": "Linux de base",
        "description": "Terminal Bash",
        "image": "tsl0922/ttyd",
    },
}

MAX_LABS_PAR_ETUDIANT = 2


# --- Fonctions du contrat ---

def creer_lab(etudiant_id: str, modele: str) -> dict:
    # 1. Le modèle existe ?
    if modele not in MODELES:
        raise ModeleInconnuError(f"Modèle inconnu : {modele}")

    # 2. L'étudiant a déjà trop de labs ?
    labs_en_cours = lister_labs(etudiant_id)
    if len(labs_en_cours) >= MAX_LABS_PAR_ETUDIANT:
        raise LimiteLabsError(
            f"{etudiant_id} a déjà {len(labs_en_cours)} lab(s) en cours"
        )

    lab_id = uuid.uuid4().hex[:8]
    ns = f"lab-{lab_id}"
    chemin = f"/lab/{lab_id}"

    # 3. Créer le namespace (un espace isolé pour ce lab)
    try:
        core.create_namespace(
            client.V1Namespace(
                metadata=client.V1ObjectMeta(
                    name=ns,
                    labels={
                        "clicklab/etudiant": etudiant_id,
                        "clicklab/modele": modele,
                        "clicklab/lab-id": lab_id,
                    },
                )
            )
        )
    except ApiException as e:
        if e.status == 403 or "forbidden" in str(e).lower():
            raise ClusterPleinError("Le cluster refuse la création") from e
        raise

    # 4. Créer le pod (le conteneur avec le terminal)
    conteneur = client.V1Container(
        name="terminal",
        image=MODELES[modele]["image"],
        command=["ttyd", "-W", "-b", chemin, "bash"],
        ports=[client.V1ContainerPort(container_port=7681)],
        resources=client.V1ResourceRequirements(
            requests={"cpu": "100m", "memory": "128Mi"},
            limits={"cpu": "500m", "memory": "512Mi"},
        ),
    )
    core.create_namespaced_pod(
        ns,
        client.V1Pod(
            metadata=client.V1ObjectMeta(name="lab", labels={"app": "lab"}),
            spec=client.V1PodSpec(containers=[conteneur]),
        ),
    )

    # 5. Créer le service (pour que le trafic arrive au pod)
    core.create_namespaced_service(
        ns,
        client.V1Service(
            metadata=client.V1ObjectMeta(name="lab"),
            spec=client.V1ServiceSpec(
                selector={"app": "lab"},
                ports=[client.V1ServicePort(port=80, target_port=7681)],
            ),
        ),
    )

    # 6. Créer l'ingress (la route d'accès depuis le navigateur)
    net.create_namespaced_ingress(
        ns,
        client.V1Ingress(
            metadata=client.V1ObjectMeta(name="lab"),
            spec=client.V1IngressSpec(
                rules=[
                    client.V1IngressRule(
                        http=client.V1HTTPIngressRuleValue(
                            paths=[
                                client.V1HTTPIngressPath(
                                    path=chemin,
                                    path_type="Prefix",
                                    backend=client.V1IngressBackend(
                                        service=client.V1IngressServiceBackend(
                                            name="lab",
                                            port=client.V1ServiceBackendPort(
                                                number=80
                                            ),
                                        )
                                    ),
                                )
                            ]
                        )
                    )
                ]
            ),
        ),
    )

    return {"lab_id": lab_id, "chemin": chemin + "/"}


def supprimer_lab(lab_id: str) -> None:
    ns = f"lab-{lab_id}"
    try:
        core.delete_namespace(ns)
    except ApiException as e:
        if e.status == 404:
            raise LabIntrouvableError(f"Lab {lab_id} introuvable") from e
        raise


def obtenir_lab(lab_id: str) -> dict:
    ns = f"lab-{lab_id}"
    try:
        namespace = core.read_namespace(ns)
    except ApiException as e:
        if e.status == 404:
            raise LabIntrouvableError(f"Lab {lab_id} introuvable") from e
        raise

    labels = namespace.metadata.labels or {}

    # Déterminer l'état du lab en regardant le pod
    etat = "creation"
    try:
        pod = core.read_namespaced_pod("lab", ns)
        phase = pod.status.phase
        if phase == "Running":
            etat = "actif"
        elif phase in ("Failed", "Unknown"):
            etat = "erreur"
    except ApiException:
        etat = "erreur"

    return {
        "lab_id": lab_id,
        "chemin": f"/lab/{lab_id}/",
        "etudiant_id": labels.get("clicklab/etudiant", ""),
        "modele": labels.get("clicklab/modele", ""),
        "etat": etat,
        "cree_a": namespace.metadata.creation_timestamp.isoformat(),
    }


def lister_labs(etudiant_id: str) -> list[dict]:
    # On cherche tous les namespaces avec le label de cet étudiant
    namespaces = core.list_namespace(
        label_selector=f"clicklab/etudiant={etudiant_id}"
    )
    resultats = []
    for ns in namespaces.items:
        lab_id = ns.metadata.labels.get("clicklab/lab-id", "")
        if lab_id:
            try:
                resultats.append(obtenir_lab(lab_id))
            except LabIntrouvableError:
                pass
    return resultats


def lister_modeles() -> list[dict]:
    return [
        {"id": m["id"], "nom": m["nom"], "description": m["description"]}
        for m in MODELES.values()
    ]
