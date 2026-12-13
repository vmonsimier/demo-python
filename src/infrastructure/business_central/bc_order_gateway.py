import json
import logging

from business.order.order_entity import OrderEntity

logger = logging.getLogger(__name__)


class BusinessCentralOrderGateway:
    """Transmet la commande à Business Central (API REST salesOrders).

    Simulé mais fonctionnel : on écrit dans les logs l'appel HTTP qu'on ferait.
    """

    def __init__(
        self,
        base_url: str = "https://api.businesscentral.dynamics.com/v2.0/<tenant>/<env>/api/v2.0",
        company_id: str = "<company-id>",
    ) -> None:
        self.base_url = base_url
        self.company_id = company_id

    def send(self, order: OrderEntity) -> None:
        body = {
            "externalDocumentNumber": order.number,
            "customerNumber": "WEB",  # client générique des ventes web (à confirmer)
            "email": order.email,
            "salesOrderLines": [
                {
                    "lineType": "Item",
                    "lineObjectNumber": line.sku,
                    "quantity": line.quantity,
                    "unitPrice": float(line.unit_price),
                }
                for line in order.lines
            ],
        }
        url = f"{self.base_url}/companies({self.company_id})/salesOrders"
        logger.info("Business Central : POST %s %s", url, json.dumps(body))
