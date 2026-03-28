import os, google.generativeai as genai # type: ignore
genai.configure(api_key="AIzaSyABWoFh_zKo6dYCbEgUYd8Hbj8oKZSfzsc")
try:
    for m in genai.list_models():
        if 'generateContent' in m.supported_generation_methods:
            print(m.name)
except Exception as e:
    print(f"ERROR: {e}")
