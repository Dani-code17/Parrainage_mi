"""Variables exposées à tous les templates."""

from parrainage.models import ParametreEvenement

# Version des fichiers statiques (CSS, JS).
#
# ⚠️ À INCRÉMENTER à chaque modification de style.css ou d'un fichier .js.
# Sans cela, les navigateurs — et Nginx, qui met les statiques en cache
# 30 jours — continuent de servir l'ancienne version aux visiteurs.
#
# Format libre, mais dated pour s'y retrouver : 2026-12-01e, 2026-12-02a…
VERSION_STATIQUE = '2026-12-02a'


def event_phase(request):
    """Expose la phase de l'événement et la version des statiques."""
    parametres = None
    try:
        parametres = ParametreEvenement.obtenir()
    except Exception:
        parametres = None

    return {
        'parametre_evenement': parametres,
        'phase_actuelle': parametres.phase_actuelle if parametres else 'inscription',
        'v_statique': VERSION_STATIQUE,
    }
