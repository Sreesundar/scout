
from orchestration.llm_client import GeminiClient


print("=== S.C.O.U.T. LLM CLIENT TEST ===")

gemini = GeminiClient()

response = gemini.generate_text(
    "You are the AI engine of S.C.O.U.T. "
    "Reply with exactly: WAR ROOM AI READY"
)

print("Model:", gemini.model)
print("Gemini response:", response)

print("\nLLM CLIENT TEST: SUCCESS")
