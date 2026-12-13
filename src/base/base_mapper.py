from typing import Protocol


class BaseMapper[S, T](Protocol):
    """Traduit un format S en un format T (ex. JSON Shopify -> OrderEntity).

    Les mappers vivent dans l'infrastructure : chaque système externe a son format.
    """

    def map(self, source: S) -> T:
        raise NotImplementedError
