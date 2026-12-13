import os
import time
from litellm import completion, completion_cost
from dotenv import load_dotenv
load_dotenv()

os.environ["GROQ_API_KEY"]=os.getenv("GROQ_API_KEY")
os.environ["GOOGLE_API_KEY"]=os.getenv("GOOGLE_API_KEY")
os.environ["SARVAM_API_KEY"]=os.getenv("SARVAM_API_KEY")

def classify_task(user_query: str) -> str:
    """Cheap classifier — uses the fastest model to decide routing."""
    cls = completion(
        model ="groq/openai/gpt-oss-20b",
        messages =[{
            "role": "user",
            "content": (
                f"Classify the following query into Exactly one word: "
                f"'code', 'summary', or 'general'. Query: {user_query}\n\nAnswer:"
            )
        }],
        max_tokens = 5
    )
    return cls.choices[0].message.content.strip().lower()

def call_with_fallbacks(model_chain, messages):
    """Try each model in order; return the first one that succeeds."""
    last_error = None
    for model in model_chain:
        try:
            return completion(model=model, messages=messages)
        except Exception as e:
            print(f"⚠ {model} failed ({type(e).__name__}), trying next...")
            last_error = e
            continue
    raise last_error

def smart_chat(user_query: str):
    """Routes to the right model based on task type, with fallbacks."""
    task = classify_task(user_query)
    
    routing ={
        "code": ["gemma-4 variants", "gemini-4-hydrogen", "groq/openai/gpt-oss-20b"],
        "summary": ["gemini-3.8-flash", "sarvam-105b", "groq/openai/gpt-oss-20b"],
        "general": ["sarvam-105b","groq/openai/gpt-oss-20b"],
    }
    model_chain = routing.get(task, routing["general"])
    
    start = time.time()
    response = call_with_fallbacks(
        model_chain=model_chain,
        messages=[{"role":"user", "content": user_query}]
    )
    latency = time.time() - start
    
    try:
        cost = completion_cost(completion_response = response)
        cost_str = f"${cost:.6f}"
    except Exception:
        cost_str = "n/a"
        
    return {
        "detected_task": task,
        "model_used":    response.model,
        "answer":        response.choices[0].message.content,
        "latency_sec":   round(latency, 2),
        "cost_usd":      cost_str
    }
    
    # Try it on three very different queries
queries = [
    "Write a Python function to compute Fibonacci numbers.",
    "Summarize the importance of attention mechanism in 2 sentences.",
    "Tell me a fun fact about elephants."
]

for q in queries:
    print("=" * 70)
    print("❓ Q:", q)
    result = smart_chat(q)
    print(f"🏷  Task:    {result['detected_task']}")
    print(f"🤖 Model:    {result['model_used']}")
    print(f"⏱ Latency: {result['latency_sec']}s")
    print(f"💸  Cost:    {result['cost_usd']}")
    print(f"📃 Answer:  {result['answer'][:200]}...")