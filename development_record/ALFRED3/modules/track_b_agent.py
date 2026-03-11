import os
import sys
import asyncio
import numpy as np
from typing import List, Any

# Setup paths
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(CURRENT_DIR)
sys.path.append(PROJECT_ROOT)

# [Load Libraries]
from lightrag import LightRAG, QueryParam
from lightrag.utils import EmbeddingFunc
from lightrag.kg.shared_storage import initialize_pipeline_status 
from llama_cpp import Llama
from FlagEmbedding import BGEM3FlagModel
from sentence_transformers import CrossEncoder

# ==============================================================================
# [CONFIGURATION] Paths & Models
# ==============================================================================
MODEL_DIR = os.path.join(PROJECT_ROOT, "model")
GGUF_PATH = os.path.join(MODEL_DIR, "gemma-2-9b-it-Q4_K_M.gguf")
TRACK_B_STORE_DIR = os.path.join(PROJECT_ROOT, "DB", "track_b_graph")

# ==============================================================================
# [MODULE 1] Model Loaders
# ==============================================================================

print(f"[System] Initializing Track B (Deep Analysis) Engine...")

# 1. Load LLM
if os.path.exists(GGUF_PATH):
    print(f"[System] Loading GGUF Model: {GGUF_PATH}")
    llm = Llama(
        model_path=GGUF_PATH,
        n_ctx=8192,         
        n_gpu_layers=-1, # GPU Enabled
        verbose=False
    )
else:
    raise FileNotFoundError(f"Model file not found: {GGUF_PATH}")

# 2. Load Embedding
print(f"[System] Loading Embedding Model (BGE-M3)...")
embed_model = BGEM3FlagModel('BAAI/bge-m3', use_fp16=True)

# 3. Load Reranker
print(f"[System] Loading Reranker Model (BGE-Reranker-v2-m3)...")
# GPU 사용 (VRAM 부족시 'cpu'로 변경)
rerank_model = CrossEncoder('BAAI/bge-reranker-v2-m3', device='cuda') 

# ==============================================================================
# [MODULE 2] LightRAG Wrappers
# ==============================================================================

async def gemma_completion(prompt: str, system_prompt: str = None, history_messages: list = [], **kwargs) -> str:
    messages = []
    if history_messages:
        messages.extend(history_messages)
        
    full_prompt = prompt
    if system_prompt:
        full_prompt = f"System Instruction: {system_prompt}\n\nUser Request: {prompt}"
    
    messages.append({"role": "user", "content": full_prompt})

    try:
        loop = asyncio.get_event_loop()
        response = await loop.run_in_executor(
            None, 
            lambda: llm.create_chat_completion(messages=messages, temperature=0.1)
        )
        return response['choices'][0]['message']['content']
    except Exception as e:
        print(f"    [!] LLM Error: {e}")
        return ""

async def bge_embedding(texts: List[str]) -> np.ndarray:
    loop = asyncio.get_event_loop()
    embeddings = await loop.run_in_executor(
        None,
        lambda: embed_model.encode(texts)['dense_vecs']
    )
    return embeddings

# [Fix] Bulletproof Reranker
async def bge_rerank(query: str, documents: List[Any], top_n: int = 10) -> List[Any]:
    """
    Reranks documents safely. Handles both String and Dictionary inputs.
    Returns Dictionary objects to prevent 'str object has no attribute copy' error.
    """
    if not documents:
        return []
    
    # 1. Prepare text pairs for CrossEncoder
    pairs = []
    for doc in documents:
        if isinstance(doc, str):
            pairs.append([query, doc])
        elif isinstance(doc, dict) and 'content' in doc:
            pairs.append([query, doc['content']])
        else:
            # Fallback for unknown objects
            pairs.append([query, str(doc)])

    # 2. Predict Scores
    loop = asyncio.get_event_loop()
    scores = await loop.run_in_executor(
        None,
        lambda: rerank_model.predict(pairs)
    )
    
    # 3. Sort and Wrap Results
    # Combine (Original Doc, Score)
    results = sorted(zip(documents, scores), key=lambda x: x[1], reverse=True)
    
    # 4. Construct Output
    # LightRAG expects objects that support .copy() (like Dicts)
    final_docs = []
    for doc, score in results[:top_n]:
        if isinstance(doc, str):
            # If input was string, upgrade it to a Dict
            final_docs.append({"content": doc, "score": float(score), "source_id": "reranked_fragment"})
        else:
            # If input was already Dict, keep it (optionally add score)
            doc['score'] = float(score)
            final_docs.append(doc)
            
    return final_docs

# ==============================================================================
# [MODULE 3] HyDE
# ==============================================================================
async def generate_hyde_context(query: str) -> str:
    print(f"    [HyDE] Generating hypothetical context for: '{query}'")
    hyde_prompt = (
        f"Do not answer the question directly. "
        f"Instead, write a concise hypothetical document fragment (about 3-4 sentences) that would contain the answer to the question.\n"
        f"Question: {query}\n"
        f"Hypothetical Document Fragment:"
    )
    fake_doc = await gemma_completion(hyde_prompt)
    print(f"    [HyDE] Generated: {fake_doc[:60]}...")
    return fake_doc

# ==============================================================================
# [CORE] Track B Manager
# ==============================================================================
class TrackBAgent:
    def __init__(self):
        if not os.path.exists(TRACK_B_STORE_DIR):
            os.makedirs(TRACK_B_STORE_DIR)
            
        self.rag = LightRAG(
            working_dir=TRACK_B_STORE_DIR,
            llm_model_func=gemma_completion,
            embedding_func=EmbeddingFunc(
                embedding_dim=1024,
                max_token_size=8192,
                func=bge_embedding
            ),
            rerank_model_func=bge_rerank
        )

    async def initialize(self):
        await self.rag.initialize_storages()
        await initialize_pipeline_status()
        print("[System] Track B (Graph + HyDE + Rerank) Ready.")

    async def ingest_file(self, file_path: str):
        if not os.path.exists(file_path):
            print(f"[Error] File not found: {file_path}")
            return
            
        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read()
            
        print(f"[Ingest] Processing '{os.path.basename(file_path)}' into Graph...")
        await self.rag.ainsert(content)
        print("[Ingest] Complete.")

    async def query(self, user_query: str, use_hyde=True):
        if use_hyde:
            await generate_hyde_context(user_query)

        print("[Query] Searching Knowledge Graph (with Reranking)...")
        
        result = await self.rag.aquery(
            user_query, 
            param=QueryParam(
                mode="hybrid",
                top_k=60
            )
        )
        return result

if __name__ == "__main__":
    async def main():
        agent = TrackBAgent()
        await agent.initialize()
        
        # Test Data
        test_text = """
        Alfred Pennyworth is the loyal butler to Bruce Wayne.
        He manages the Batcomputer and gathers intelligence for Batman in Gotham City.
        Master Hong is currently developing Alfred using an RTX 4050 laptop.
        Gemma-2-9b is a high-performance language model developed by Google.
        The Batcomputer uses BGE-M3 for embeddings and LightRAG for graph analysis.
        """
        print("\n--- [Phase 1] Ingesting Knowledge ---")
        await agent.rag.ainsert(test_text)
        
        q = "What hardware is Master Hong using for development?"
        print(f"\n--- [Phase 2] HyDE & Graph Query: '{q}' ---")
        answer = await agent.query(q)
        
        print(f"\n[Alfred (Track B) Response]:\n{answer}")

    asyncio.run(main())