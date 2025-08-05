# import os
# import sys
# from typing import Optional
# from utils.rag_search import get_rag_context, retrieve_relevant_chunks
# from utils.rag_search import get_rag_context, retrieve_relevant_chunks

# def register_tools(mcp):
#     @mcp.tool(
#       name="rag_query",
#       description=(
#         "Run a Retrieval-Augmented-Generation query over Insight Data docs. "
#         "Returns an answer grounded in our source material."
#       ),
#       parameters={
#         "type":"object",
#         "properties":{
#           "question":{
#             "type":"string",
#             "description":"The user’s natural-language question."
#           }
#         },
#         "required":["question"]
#       }
#     )
#     def rag_query(question: str) -> str:
#         # 1) grab your prebuilt embeddings DB, or S3-download it
#         # 2) call get_rag_context(question) → list of passages
#         # 3) build your prompt via build_rag_prompt(...)
#         # 4) call_llm(prompt) → model reply
#         # 5) parse and return final text via parse_rag_response(...)
#         context = get_rag_context(question)
#         prompt  = build_rag_prompt(question, context)
#         raw     = call_llm(prompt)
#         return parse_rag_response(raw)

# # tell the system what to export
# __all__ = ["register_tools"]