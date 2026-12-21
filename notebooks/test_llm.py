"""Quick connection test for the LLM in .env (makes 1 real API call)."""
from regintel.llm.client import LLM

llm = LLM(use_cache=False)          # skip the cache so this really calls the API
print("model:", llm.model)
print("reply:", llm.chat([{"role": "user", "content": 'Reply with JSON: {"ok": true}'}]))