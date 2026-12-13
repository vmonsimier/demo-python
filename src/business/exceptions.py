"""Erreurs métier levées par les repositories.

Le métier ne voit jamais d'erreur de base de données : chaque implémentation traduit les siennes.
"""


class OrderNotFound(Exception):
    """La commande à mettre à jour n'est pas enregistrée."""


class OrderAlreadyExists(Exception):
    """Une commande avec le même id ou le même external_id est déjà enregistrée."""
