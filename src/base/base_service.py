class BaseService:
    """Un service porte un cas d'usage.

    Il reçoit ses dépendances (repository, gateways) dans son constructeur :
    c'est l'appelant (api.py, un test) qui choisit les implémentations.
    """
