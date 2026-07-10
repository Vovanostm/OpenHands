"""Embedding service supporting multiple providers."""

from abc import ABC, abstractmethod
from enum import Enum

from openhands.core.logger import openhands_logger as logger


class EmbeddingProvider(str, Enum):
    """Supported embedding providers."""

    OPENAI = 'openai'
    SENTENCE_TRANSFORMERS = 'sentence-transformers'
    VOYAGE = 'voyage'


class BaseEmbedder(ABC):
    """Abstract base class for embedding providers."""

    @abstractmethod
    async def embed_text(self, text: str) -> list[float]:
        """Embed a single text string.

        Args:
            text: Text to embed

        Returns:
            Embedding vector
        """
        pass

    @abstractmethod
    async def embed_batch(self, texts: list[str]) -> list[list[float]]:
        """Embed multiple texts in batch.

        Args:
            texts: List of texts to embed

        Returns:
            List of embedding vectors
        """
        pass

    @property
    @abstractmethod
    def embedding_dim(self) -> int:
        """Return the dimension of embeddings."""
        pass


class OpenAIEmbedder(BaseEmbedder):
    """OpenAI embedding provider using text-embedding-3-small."""

    def __init__(self, model: str = 'text-embedding-3-small', api_key: str | None = None):
        """Initialize OpenAI embedder.

        Args:
            model: OpenAI embedding model name
            api_key: OpenAI API key (defaults to OPENAI_API_KEY env var)
        """
        self.model = model
        self.api_key = api_key
        self._client = None
        self._dim = 1536 if 'small' in model else 3072

    def _get_client(self):
        """Lazy initialization of OpenAI client."""
        if self._client is None:
            try:
                from openai import AsyncOpenAI

                self._client = AsyncOpenAI(api_key=self.api_key)
                logger.info(f'Initialized OpenAI embedder with model {self.model}')
            except ImportError:
                logger.error('openai package not installed')
                raise
        return self._client

    async def embed_text(self, text: str) -> list[float]:
        """Embed a single text."""
        result = await self.embed_batch([text])
        return result[0]

    async def embed_batch(self, texts: list[str]) -> list[list[float]]:
        """Embed multiple texts."""
        client = self._get_client()

        try:
            response = await client.embeddings.create(input=texts, model=self.model)
            embeddings = [item.embedding for item in response.data]
            logger.debug(f'Generated {len(embeddings)} embeddings')
            return embeddings
        except Exception as e:
            logger.error(f'Failed to generate embeddings: {e}')
            raise

    @property
    def embedding_dim(self) -> int:
        """Return embedding dimension."""
        return self._dim


class SentenceTransformersEmbedder(BaseEmbedder):
    """Local embedding using sentence-transformers."""

    def __init__(self, model: str = 'all-MiniLM-L6-v2'):
        """Initialize sentence-transformers embedder.

        Args:
            model: Model name from HuggingFace
        """
        self.model = model
        self._model_instance = None
        self._dim = None

    def _get_model(self):
        """Lazy initialization of model."""
        if self._model_instance is None:
            try:
                from sentence_transformers import SentenceTransformer

                self._model_instance = SentenceTransformer(self.model)
                self._dim = self._model_instance.get_sentence_embedding_dimension()
                logger.info(f'Loaded sentence-transformers model {self.model}')
            except ImportError:
                logger.error(
                    'sentence-transformers not installed. Install with: pip install sentence-transformers'
                )
                raise
        return self._model_instance

    async def embed_text(self, text: str) -> list[float]:
        """Embed a single text."""
        model = self._get_model()
        embedding = model.encode(text, convert_to_numpy=True)
        return embedding.tolist()

    async def embed_batch(self, texts: list[str]) -> list[list[float]]:
        """Embed multiple texts."""
        model = self._get_model()
        embeddings = model.encode(texts, convert_to_numpy=True)
        return embeddings.tolist()

    @property
    def embedding_dim(self) -> int:
        """Return embedding dimension."""
        if self._dim is None:
            self._get_model()
        return self._dim


class EmbeddingService:
    """Unified embedding service supporting multiple providers."""

    def __init__(
        self,
        provider: str = 'openai',
        model: str | None = None,
        api_key: str | None = None,
    ):
        """Initialize embedding service.

        Args:
            provider: Provider name (openai, sentence-transformers, voyage)
            model: Model name (provider-specific)
            api_key: API key if required
        """
        self.provider = EmbeddingProvider(provider)
        self.embedder = self._create_embedder(model, api_key)

    def _create_embedder(
        self, model: str | None, api_key: str | None
    ) -> BaseEmbedder:
        """Create embedder instance based on provider."""
        if self.provider == EmbeddingProvider.OPENAI:
            model = model or 'text-embedding-3-small'
            return OpenAIEmbedder(model=model, api_key=api_key)
        elif self.provider == EmbeddingProvider.SENTENCE_TRANSFORMERS:
            model = model or 'all-MiniLM-L6-v2'
            return SentenceTransformersEmbedder(model=model)
        else:
            raise ValueError(f'Unsupported provider: {self.provider}')

    async def embed_text(self, text: str) -> list[float]:
        """Embed a single text string.

        Args:
            text: Text to embed

        Returns:
            Embedding vector
        """
        return await self.embedder.embed_text(text)

    async def embed_batch(self, texts: list[str]) -> list[list[float]]:
        """Embed multiple texts in batch.

        Args:
            texts: List of texts to embed

        Returns:
            List of embedding vectors
        """
        return await self.embedder.embed_batch(texts)

    @property
    def embedding_dim(self) -> int:
        """Return the dimension of embeddings."""
        return self.embedder.embedding_dim
