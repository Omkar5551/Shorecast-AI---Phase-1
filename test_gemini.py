
from dotenv import load_dotenv
from google import genai
import os

load_dotenv()

api_key = os.getenv("GEMINI_API_KEY")

if not api_key:
    print("Gemini API key not found in .env")
else:
    try:
        client = genai.Client(api_key=api_key)

        response = client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents="Reply: ShoreCast AI Gemini connection successful."
        )

        print("Gemini API connected successfully!")
        print(response.text)

        client.close()

    except Exception as e:
        print("Gemini connection failed:")
        print(e)
