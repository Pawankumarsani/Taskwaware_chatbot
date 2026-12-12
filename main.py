import os
from litellm import completion, completion_cost
from dotenv import load_dotenv
load_dotenv()

os.environ["GROQ_API_KEY"]=os.getenv("GROQ_API_KEY")
os.environ["GOOGLE_API_KEY"]=os.getenv("GOOGLE_API_KEY")
os.environ["SARVAM_API_KEY"]=os.getenv("SARVAM_API_KEY")

def classify_task(user_query: str) -> str:
    """Cheap classifier — uses the fastest model to decide routing."""
    cls = completion(
        model ="groq/llama-3.3-70b-versatile",
        messages =[{
            "role": "user",
            "content": (
                f"Classify the following query into Exactly one word: "
                f"'code', 'summary', or 'general'. Query: {user_query}\n\nAnswer:"
            )
        }],
        max_token = 5
    )
    return cls.choices[0].message.content.strip().lower()

def call_with_fallbacks(model_chain, messages):
    """Try each model in order; return the first one that succeeds."""
    last_error = None 