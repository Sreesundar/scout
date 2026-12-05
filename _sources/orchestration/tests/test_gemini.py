
import os

from dotenv import load_dotenv
from google import genai


# Load credentials from the project .env file.
load_dotenv()

api_key = os.getenv("GEMINI_API_KEY")

if not api_key:
    raise RuntimeError(
        "GEMINI_API_KEY not found. Check your .env file."
    )


# Create Gemini client.
client = genai.Client(api_key=api_key)

# Send a simple test prompt.
response = client.models.generate_content(
    model="gemini-3.8-flash",
    contents=(
        "You are the AI engine of S.C.O.U.T., "
        "a Clash of Clans strategy assistant. "
        "Reply with: S.C.O.U.T. GEMINI CONNECTION SUCCESSFUL"
    ),
)

print("=== GEMINI CONNECTION TEST ===")
print(response.text)
