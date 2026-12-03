class MoteurError(Exception):
    """Erreur de base du moteur ClickLab."""

class ModeleInconnuError(MoteurError):
    """Le modèle de lab demandé n'existe pas."""

class ClusterPleinError(MoteurError):
    """Le cluster n'a plus assez de ressources."""

class LimiteLabsError(MoteurError):
    """L'étudiant a atteint le nombre maximum de labs."""

class LabIntrouvableError(MoteurError):
    """Le lab demandé n'existe pas ou a été supprimé."""
