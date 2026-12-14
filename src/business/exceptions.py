"""Erreurs métier, levées par les entités et les repositories.

Le métier ne voit jamais d'erreur de base de données : chaque repository traduit les siennes
en erreurs de ce fichier.
"""


class InvalidTransition(Exception):
    """Changement de statut interdit."""


class OrderNotFound(Exception):
    """La commande à mettre à jour n'est pas enregistrée."""


class OrderAlreadyExists(Exception):
    """Une commande avec le même id ou le même external_id est déjà enregistrée."""


class WebhookNotFound(Exception):
    """Le webhook à mettre à jour n'est pas enregistré."""


class WebhookAlreadyExists(Exception):
    """Un webhook avec le même id ou le même external_id est déjà enregistré."""
