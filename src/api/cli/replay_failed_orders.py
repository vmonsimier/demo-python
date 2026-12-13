"""SIMULÉ. Rejoue les commandes en erreur (statut FAILED).

Usage prévu : python -m api.cli.replay_failed_orders

Principe, pour chaque commande FAILED lue dans le repository :
    order.change_status(PENDING)          # FAILED -> PENDING : autorisé par la table
    erp_order_gateway.send(order)         # même gateway que l'API, choisi par ERP_TARGET
    SENT_TO_ERP ou FAILED avec la raison, puis repository.update(order)

Il manque une méthode list_failed() au repository : on l'ajoutera avec ce script.
"""


def main() -> None:
    raise NotImplementedError("Simulé : voir la docstring du module.")


if __name__ == "__main__":
    main()
