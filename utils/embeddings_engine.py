import os
from typing import List, Union, Dict, Any
from utils.logger import Logger

class EmbeddingsEngine:
    _model = None

    @classmethod
    def get_model(cls) -> Any:
        if cls._model is None:
            try:
                # Disable warning outputs from HuggingFace to keep logs clean
                os.environ["TOKENIZERS_PARALLELISM"] = "false"
                from sentence_transformers import SentenceTransformer
                Logger.info("Loading local embeddings model 'all-MiniLM-L6-v2' on CPU...")
                cls._model = SentenceTransformer('all-MiniLM-L6-v2')
                Logger.success("Embeddings model loaded successfully.")
            except Exception as e:
                Logger.error(f"Failed to load sentence-transformers model: {e}")
                raise e
        return cls._model

    @classmethod
    def get_embeddings(cls, texts: Union[str, List[str]]) -> List[List[float]]:
        model = cls.get_model()
        if isinstance(texts, str):
            texts = [texts]
        
        # sentence-transformers encodes the strings to numpy array
        embeddings = model.encode(texts)
        if hasattr(embeddings, "tolist"):
            return embeddings.tolist()
        return [list(map(float, emb)) for emb in embeddings]
