from pinecone import Pinecone
from config import settings

class LazyIndex:
    def __init__(self):
        self._index = None

    def _get_index(self):
        if self._index is None:
            if not settings.PINECONE_API_KEY:
                raise ValueError(
                    "PINECONE_API_KEY is not specified. Please set it in your .env file."
                )
            if not settings.PINECONE_INDEX_NAME:
                raise ValueError(
                    "PINECONE_INDEX_NAME is not specified. Please set it in your .env file."
                )
            pc = Pinecone(api_key=settings.PINECONE_API_KEY)
            self._index = pc.Index(settings.PINECONE_INDEX_NAME)
            print("Pinecone Connected")
        return self._index

    def __getattr__(self, name):
        return getattr(self._get_index(), name)

index = LazyIndex()