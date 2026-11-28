"""Optional semantic similarity service.

The application continues working when sentence-transformers
or its embedding model is unavailable.
"""

import logging

logger = logging.getLogger(__name__)

_model = None
_model_checked = False


def _get_model():
    global _model, _model_checked

    if _model_checked:
        return _model

    _model_checked = True

    try:
        from sentence_transformers import SentenceTransformer

        _model = SentenceTransformer("all-MiniLM-L6-v2")
        logger.info("Embedding model loaded successfully.")

    except Exception as exc:
        logger.warning("Embedding model unavailable: %s", exc)
        _model = None

    return _model


def similarity_matrix(first: list[str], second: list[str]):
    """Return cosine similarity matrix, or None if unavailable."""

    if not first or not second:
        return None

    model = _get_model()

    if model is None:
        return None

    try:
        import numpy as np

        first_embeddings = model.encode(
            first,
            convert_to_numpy=True,
            normalize_embeddings=True,
        )

        second_embeddings = model.encode(
            second,
            convert_to_numpy=True,
            normalize_embeddings=True,
        )

        return np.matmul(first_embeddings, second_embeddings.T)

    except Exception as exc:
        logger.warning("Semantic similarity failed: %s", exc)
        return None
    


    