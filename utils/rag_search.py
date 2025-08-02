import os
import time
import numpy as np
from typing import List, Tuple, Optional
from openai import OpenAI
import duckdb

# Configuration
S3_BUCKET = "insightdatallc.com"
S3_DUCK_KEY = "rag_embeddings.duckdb"
DUCK_LOCAL_PATH = "/tmp/rag_embeddings.duckdb"

# Initialize OpenAI client
client = OpenAI(api_key=os.getenv("OPENAI_INSIGHTBOT_API_KEY"))

def get_embedding(text: str, model: str = "text-embedding-3-small", retries: int = 3) -> List[float]:
    """Generate embedding for text with retry logic."""
    for attempt in range(retries):
        try:
            response = client.embeddings.create(model=model, input=text)
            return response.data[0].embedding
        except Exception as e:
            if attempt < retries - 1:
                time.sleep(2)
            else:
                raise e

def cosine_similarity(a: List[float], b: List[float]) -> float:
    """Compute cosine similarity between two vectors."""
    a, b = np.array(a), np.array(b)
    return float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b)))

def init_db_connection() -> duckdb.DuckDBPyConnection:
    """Initialize DuckDB connection, downloading from S3 if needed."""
    import boto3
    s3 = boto3.client("s3")
    
    if not os.path.exists(DUCK_LOCAL_PATH):
        s3.download_file(S3_BUCKET, S3_DUCK_KEY, DUCK_LOCAL_PATH)
    
    return duckdb.connect(DUCK_LOCAL_PATH)

def retrieve_relevant_chunks(
    query: str, 
    top_k: int = 3, 
    similarity_threshold: float = 0.0,
    db_conn: Optional[duckdb.DuckDBPyConnection] = None
) -> List[Tuple[str, str, float]]:
    """
    Retrieve relevant chunks for a query using semantic search.
    
    Args:
        query: The user query to search for
        top_k: Number of top results to return
        similarity_threshold: Minimum similarity score (0.0 to 1.0)
        db_conn: Optional existing database connection
    
    Returns:
        List of tuples: (source, chunk_text, similarity_score)
    """
    # Generate query embedding
    query_embedding = get_embedding(query)
    
    # Get database connection
    if db_conn is None:
        db_conn = init_db_connection()
    
    # Fetch all chunks and embeddings
    results = db_conn.execute("SELECT source, chunk, embedding FROM rag_chunks").fetchall()
    
    # Compute similarities and filter
    scored_chunks = []
    for source, chunk, embedding in results:
        similarity = cosine_similarity(query_embedding, embedding)
        if similarity >= similarity_threshold:
            scored_chunks.append((source, chunk, similarity))
    
    # Sort by similarity and return top_k
    scored_chunks.sort(key=lambda x: x[2], reverse=True)
    return scored_chunks[:top_k]

def format_rag_context(chunks: List[Tuple[str, str, float]]) -> str:
    """Format retrieved chunks into a context string for LLM."""
    if not chunks:
        return ""
    
    context_parts = []
    for source, chunk, score in chunks:
        context_parts.append(f"Source: {source} (relevance: {score:.3f})\n{chunk}")
    
    return "\n\n---\n\n".join(context_parts)

def get_rag_context(
    query: str, 
    top_k: int = 3, 
    similarity_threshold: float = 0.0,
    db_conn: Optional[duckdb.DuckDBPyConnection] = None
) -> str:
    """
    Main function to get RAG context for a query.
    
    Args:
        query: The user query
        top_k: Number of top results
        similarity_threshold: Minimum similarity score
        db_conn: Optional database connection
    
    Returns:
        Formatted context string for LLM
    """
    chunks = retrieve_relevant_chunks(query, top_k, similarity_threshold, db_conn)
    return format_rag_context(chunks) 