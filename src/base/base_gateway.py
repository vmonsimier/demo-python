from typing import Protocol


class BaseGateway(Protocol):
    """Système externe avec lequel on échange (ERP, site e-commerce).

    Chaque gateway métier déclare ses propres méthodes ; l'infrastructure les implémente.
    """
