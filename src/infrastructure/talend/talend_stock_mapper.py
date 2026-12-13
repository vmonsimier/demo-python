from business.stock.stock_entity import StockEntity


class TalendStockMapper:
    """SIMULÉ. Ligne de l'export stock AS/400 produit par Talend -> StockEntity.

    Exemple attendu : {"ARTCOD": "GIEN-ASSIETTE-27", "QTEDIS": "000012"}.
    """

    def map(self, source: dict[str, str]) -> StockEntity:
        raise NotImplementedError("Simulé : format exact de l'export stock à confirmer.")
