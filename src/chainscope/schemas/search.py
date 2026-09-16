from pydantic import BaseModel


class SearchResponse(BaseModel):
    transactions: list[dict]
    blocks: list[dict]
    addresses: list[str]
    labels: list[dict]
    watchlists: list[dict]
    alerts: list[dict]
    investigations: list[dict]
