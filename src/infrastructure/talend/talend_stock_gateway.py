from business.stock.stock_entity import StockEntity


class TalendStockGateway:
    """SIMULÉ. Lit le stock AS/400 exporté par Talend (implémente ErpStockGateway).

    En vrai : lecture du fichier ou de la table d'export, chaque ligne passée
    au TalendStockMapper.
    """

    def read_stock(self) -> list[StockEntity]:
        raise NotImplementedError("Simulé : lecture de l'export stock Talend.")
