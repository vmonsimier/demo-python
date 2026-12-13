"""SIMULÉ. Rejoue les commandes en erreur (statut FAILED).

Usage prévu : python -m api.cli.replay_failed_orders

Principe, pour chaque commande FAILED lue dans le repository :
    order.retry()                         # FAILED -> PENDING (règle portée par l'entité)
    erp_order_gateway.send(order)         # même gateway que l'API, choisi par ERP_TARGET
    order.mark_sent_to_erp() ou order.mark_failed(raison), puis repository.update(order)

Il manque une méthode list_failed() au repository : on l'ajoutera avec ce script.
"""


def main() -> None:
    raise NotImplementedError("Simulé : voir la docstring du module.")


if __name__ == "__main__":
    main()
