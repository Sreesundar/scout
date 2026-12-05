
import os
import requests
from dotenv import load_dotenv

load_dotenv()

api_key = os.getenv("GEMINI_API_KEY")

if not api_key:
    raise RuntimeError("GEMINI_API_KEY is missing.")

model = "gemini-3.5-flash-lite"

url = (
    f"https://generativelanguage.googleapis.com/v1beta/"
    f"models/{model}:generateContent"
)

headers = {
    "x-goog-api-key": api_key,
    "Content-Type": "application/json",
}

payload = {
    "contents": [
        {
            "parts": [
                {
                    "text": (
                        "Reply with exactly: "
                        "SCOUT REST GENERATION SUCCESS"
                    )
                }
            ]
        }
    ]
}

print(f"=== TESTING {model} ===")

try:
    response = requests.post(
        url,
        headers=headers,
        json=payload,
        timeout=45,
    )

    print("HTTP Status:", response.status_code)

    if response.status_code == 200:
        data = response.json()
        answer = data["candidates"][0]["content"]["parts"][0]["text"]

        print("GENERATION SUCCESS!")
        print("Gemini:", answer)
    else:
        print("GENERATION FAILED")
        print(response.text[:2000])

except requests.exceptions.RequestException as error:
    print("NETWORK ERROR:", type(error).__name__)
    print(str(error))
