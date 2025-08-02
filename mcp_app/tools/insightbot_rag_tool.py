import os
import sys
from typing import Optional

# Dynamically resolve repo root based on current file location
current_dir = os.path.dirname(os.path.abspath(__file__))
repo_root = os.path.abspath(os.path.join(current_dir, "..", ".."))
if repo_root not in sys.path:
    sys.path.insert(0, repo_root)

from utils.rag_search import get_rag_context, retrieve_relevant_chunks


def register_tools(mcp):
    @mcp.tool()
    def retrieve_insightbot_context(
        user_query: str, 
        top_k: int = 3,
        similarity_threshold: float = 0.0
    ) -> str:
        """
        Retrieve relevant context from InsightBot's knowledge base for answering questions about:
        - DC Metro Graph project (traffic patterns, ridership data, station details)
        - Stock Index Forecasting project (economic indicators, modeling choices)
        - Related Insight Data LLC work

        This tool searches through embedded documentation chunks to find the most relevant
        information for answering user queries about InsightBot's supported topics.

        Args:
            user_query: The user's question or statement needing context
            top_k: Number of top relevant chunks to retrieve (default: 3)
            similarity_threshold: Minimum similarity score for chunks (0.0 to 1.0, default: 0.0)

        Returns:
            A formatted string containing relevant context chunks with source information and similarity scores.
            Returns empty string if no relevant chunks found.
        """
        try:
            context = get_rag_context(
                query=user_query,
                top_k=top_k,
                similarity_threshold=similarity_threshold
            )
            
            if not context.strip():
                return "No relevant context found for this query."
            
            return context
            
        except Exception as e:
            return f"Error retrieving context: {str(e)}"

    @mcp.tool()
    def search_insightbot_knowledge(
        user_query: str,
        top_k: int = 5,
        include_scores: bool = True
    ) -> str:
        """
        Search InsightBot's knowledge base and return detailed results with metadata.
        
        This tool provides more detailed search results including source files, 
        similarity scores, and chunk content for debugging and analysis.

        Args:
            user_query: The user's question or statement
            top_k: Number of top results to return (default: 5)
            include_scores: Whether to include similarity scores in output (default: True)

        Returns:
            A detailed formatted string with search results including sources, scores, and content snippets.
        """
        try:
            chunks = retrieve_relevant_chunks(user_query, top_k=top_k)
            
            if not chunks:
                return "No relevant documents found in the knowledge base."
            
            output = []
            for idx, (source, chunk, score) in enumerate(chunks, 1):
                snippet = chunk.strip().replace("\n", " ")
                if len(snippet) > 300:
                    snippet = snippet[:300] + "..."
                
                if include_scores:
                    output.append(f"{idx}. Score: {score:.4f} | Source: {source}\nSnippet: {snippet}\n")
                else:
                    output.append(f"{idx}. Source: {source}\nSnippet: {snippet}\n")
            
            return "\n".join(output)
            
        except Exception as e:
            return f"Error searching knowledge base: {str(e)}"

    @mcp.tool()
    def get_insightbot_topics() -> str:
        """
        Get an overview of the topics covered in InsightBot's knowledge base.
        
        Returns:
            A summary of the main topics and projects covered in the knowledge base.
        """
        return """InsightBot's knowledge base covers the following topics:

1. DC Metro Graph Project
   - Traffic patterns and ridership data
   - Station details and connectivity
   - Metro system analysis and insights

2. Stock Index Forecasting Project
   - Economic indicators and their impact
   - Modeling choices and methodologies
   - S&P 500 forecasting techniques

3. Related Insight Data LLC Work
   - Web scraping projects
   - Data analysis methodologies
   - Project documentation and insights

All queries should be related to these topics. For questions outside this scope, 
InsightBot will politely redirect users to these supported areas.""" 