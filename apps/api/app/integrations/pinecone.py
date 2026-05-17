from app.core.config import Settings
from app.models.schemas import RagReference


class PineconeClient:
    def __init__(self, settings: Settings):
        self.settings = settings

    async def query(self, query_text: str, top_k: int) -> list[RagReference]:
        if self.settings.offline_mode or not self.settings.pinecone_api_key:
            return []

        # Production wiring lives here: embed query_text, call Pinecone, map matches.
        # The MVP keeps this boundary explicit so offline/local search remains reliable.
        return []

    async def upsert_chunks(self, document_id: str, chunks: list[str]) -> str:
        if self.settings.offline_mode or not self.settings.pinecone_api_key:
            return "local_only"
        return "queued_for_pinecone"

