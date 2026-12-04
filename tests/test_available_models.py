
from google import genai
from dotenv import load_dotenv
import os

load_dotenv()

client = genai.Client(
    api_key=os.getenv("GEMINI_API_KEY")
)

print("=== AVAILABLE GEMINI MODELS ===")

for model in client.models.list():
    name = model.name

    if "gemini" in name.lower():
        print(name)
