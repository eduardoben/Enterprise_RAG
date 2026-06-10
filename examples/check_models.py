"""
Quick utility to check available Google AI models for embeddings.
"""

import os
from dotenv import load_dotenv

load_dotenv()

import google.generativeai as genai

api_key = os.getenv("GOOGLE_GENAI_API_KEY")
if not api_key:
    print("ERROR: GOOGLE_GENAI_API_KEY not set")
    exit(1)

genai.configure(api_key=api_key)

print("Available Google AI models:")
print("-" * 60)

for model in genai.list_models():
    if "embed" in model.name.lower():
        print(f"  {model.name}")
        print(f"    Display: {model.display_name}")
        print(f"    Description: {model.description[:100]}...")
        print()
