import google.generativeai as genai
from dotenv import load_dotenv
import os

load_dotenv()
api_key = os.getenv("GOOGLE_API_KEY")

genai.configure(api_key = api_key)

model = genai.GenerativeModel("gemini-2.5-flash")

response = model.generate_content("say hello world")

print(response.text)