import faiss # type: ignore
import numpy as np # type: ignore
import json
import os
from typing import List, Optional, Any, cast

# Standard import
from sentence_transformers import SentenceTransformer # type: ignore

# Knowledge Base: Small set of police/legal rules
KNOWLEDGE_FILE = "police_knowledge.json"

def load_knowledge() -> List[str]:
    """Loads police knowledge from JSON or returns default rules."""
    if os.path.exists(KNOWLEDGE_FILE):
        try:
            with open(KNOWLEDGE_FILE, "r") as f:
                content = json.load(f)
                if isinstance(content, list):
                    return [str(x) for x in content]
        except Exception:
            pass
    return [
        "FIR (First Information Report) must be filed immediately for cognizable offenses.",
        "For Vehicle Theft: Provide registration and location details.",
        "Emergency Contact: Call 100 or 112 immediately."
    ]

KNOWLEDGE_BASE = load_knowledge()

class RAGEngine:
    def __init__(self):
        self.docs: List[str] = KNOWLEDGE_BASE
        self.dimension: int = 384  # MiniLM-L6-v2 embedding dimension
        self.index: Any = None
        self.model: Any = None

    def _initialize(self):
        """Builds or loads the FAISS index lazily."""
        if self.index is not None and self.model is not None:
            return
            
        print("Initializing RAG engine (Loading model and building index)...")
        try:
            # Force initialization and use Any to bypass strict linters
            self.model = SentenceTransformer('all-MiniLM-L6-v2')
            self.index = faiss.IndexFlatL2(self.dimension)
            
            m = cast(Any, self.model)
            idx = cast(Any, self.index)
            
            if m is not None and idx is not None:
                # Build index
                embeddings = m.encode(self.docs)
                idx.add(np.array(embeddings).astype('float32'))
                print(f"RAG Engine ready with {len(self.docs)} documents.")
        except Exception as e:
            print(f"Failed to initialize RAG Engine: {e}")

    def retrieve(self, query: str, k: int = 2) -> List[str]:
        """Retrieves top k relevant documents for a given query."""
        if not query:
            return []
        
        try:
            self._initialize()
            
            # Use Any to definitively silence errors related to types the linter isn't aware of
            m: Any = self.model
            idx: Any = self.index
            
            if m is None or idx is None:
                return []

            # Perform search and explicitly handle return as Any
            q_embed: Any = m.encode([query])
            res: Any = idx.search(np.array(q_embed).astype('float32'), k)
            
            # D, I = search_results
            indices: Any = res[1]
            
            retrieved_docs: List[str] = []
            if indices is not None:
                if len(indices) > 0:
                    # Casting to Any before indexing shuts up the 'Sized' error
                    row = cast(Any, indices)[0]
                    for idx_val in row:
                        if idx_val != -1 and idx_val < len(self.docs):
                            retrieved_docs.append(self.docs[idx_val])
            
            return retrieved_docs
        except Exception as e:
            print(f"RAG Retrieval error: {e}")
            return []

# Singleton instance
rag_engine = RAGEngine()
