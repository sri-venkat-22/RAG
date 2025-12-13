# server_side_fastapi.py (The new server file)

import uvicorn
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Optional  # <--- ADD THIS IMPORT
from uni_rag_agent import UniRAGAgent

# Initialize your model once when the server starts
print("Loading Uni-RAG Agent... please wait. This includes model loading and KB ingestion.")
try:
    rag_agent = UniRAGAgent()
except Exception as e:
    print(f"FATAL ERROR during RAG initialization: {e}")
    rag_agent = None

app = FastAPI(title="Uni-RAG Query Server")


# Define the data format for the request
class QueryRequest(BaseModel):
    text: str


# Define the data format for the response (to match what we return)
class QueryResponse(BaseModel):
    response: str
    source: Optional[str] = None  # 'Optional' is now defined


@app.post("/ask", response_model=QueryResponse)
async def ask_question(request: QueryRequest):
    if rag_agent is None:
        raise HTTPException(status_code=503, detail="RAG Agent failed to initialize on startup.")

    try:
        print(f"Received query: {request.text}")

        # Run your model's asynchronous RAG inference method
        rag_data = await rag_agent.get_rag_response(request.text)

        # The Streamlit client expects a key called "response",
        # so we flatten the result, even though we now return source data.
        return QueryResponse(
            response=rag_data.get("response", "Error: No response generated."),
            source=rag_data.get("source")
        )

    except Exception as e:
        print(f"Exception during query processing: {e}")
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)