"""RAG configuration for OpenHands."""

from dataclasses import dataclass


@dataclass
class RAGConfig:
    """Configuration for RAG (Retrieval-Augmented Generation) system."""

    enabled: bool = False
    vector_store_type: str = 'qdrant'
    qdrant_url: str = 'http://localhost:6333'
    qdrant_api_key: str | None = None
    embedding_provider: str = 'openai'
    embedding_model: str = 'text-embedding-3-small'
    embedding_api_key: str | None = None
    chunk_size: int = 1000
    chunk_overlap: int = 200
    top_k_retrieval: int = 5
    hybrid_search_enabled: bool = True
    adr_directory: str = 'docs/architecture/decisions'
    index_external_kb: bool = True
    cache_embeddings: bool = True
    use_in_memory_store: bool = False

    @classmethod
    def from_dict(cls, config_dict: dict) -> 'RAGConfig':
        """Create RAGConfig from dictionary.

        Args:
            config_dict: Configuration dictionary

        Returns:
            RAGConfig instance
        """
        return cls(**{k: v for k, v in config_dict.items() if hasattr(cls, k)})
