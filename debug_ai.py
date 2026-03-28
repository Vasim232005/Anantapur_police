import os
import google.generativeai as genai
from rag_engine import rag_engine

# Use the key from the user's run.bat
os.environ["GEMINI_API_KEY"] = "AIzaSyABWoFh_zKo6dYCbEgUYd8Hbj8oKZSfzsc"
api_key = os.getenv("GEMINI_API_KEY")
genai.configure(api_key=api_key)
model = genai.GenerativeModel("gemini-2.0-flash")

text = "Someone stole my bike"
context = rag_engine.retrieve(text)
print(f"Retrieved Context: {context}")

prompt = f"Use this context: {context}\n\nUser: {text}\nRespond as an AI police officer."
try:
    response = model.generate_content(prompt)
    print(f"Gemini Response: {response.text}")
except Exception as e:
    print(f"Gemini Error: {e}")
