import openai  # you can consider choosing other llms
from typing import Any, Dict, List

SYSTEM_PROMPT = """
You are a regulatory compliance assistant. You are provided with retrieved text chunks from institutional policy documents.
1. Answer the user's question using ONLY the provided context.
2. If the answer is not in the context, state that you cannot find the information.
3. CITE YOUR SOURCES. For every claim, add a citation like [Source: {title}, Page: {page_number}].
4. Maintain a professional, objective tone.
"""

def generate_response(query: str, contexts: List[Dict[str, Any]]) -> str:
    # Build a combined context string
    formatted_context = ""
    for c in contexts:
        meta = c['metadata']
        formatted_context += f"--- {meta['title']} (Page {meta['page_number']}) ---\n{c['text']}\n\n"

    # Call LLM using your preferred llm client
    response = openai.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": f"Question: {query}\n\nContext:\n{formatted_context}"}
        ],
        temperature=0.2
    )
    return response.choices[0].message.content
