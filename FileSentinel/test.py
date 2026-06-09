# import requests
# import json

# API_KEY = "AIzaSyAkZEhK4n-vPV5K8XR1QW3aCL41lY_cKU0"
# MODEL = "models/text-bison@001"  # or the Gemini model name if available
# URL = f"https://generativeai.googleapis.com/v1beta2/{MODEL}:generateText?key={API_KEY}"

# prompt = "What is the capital of France?"

# payload = {
#     "prompt": {
#         "text": prompt
#     },
#     "temperature": 0.2,
#     "maxOutputTokens": 128
# }

# resp = requests.post(URL, json=payload)
# resp.raise_for_status()
# data = resp.json()

# # Extract generated text (structure may vary by API version)
# generated = data.get("candidates", [{}])[0].get("output", "")
# print("Prompt:", prompt)
# print("Response:", generated)



# import google.generativeai as genai

# try:
#     genai.configure(api_key="YOUR_API_KEY_HERE")
#     model = genai.GenerativeModel("gemini-1.5-flash")
#     response = model.generate_content("What is photosynthesis?")
#     print(response.text)
# except Exception as e:
#     print(f"Error: {e}")



# import requests
# import json

# # Get your API key from: https://ai.google.dev/
# API_KEY = "AIzaSyAkZEhK4n-vPV5K8XR1QW3aCL41lY_cKU0"

# # Gemini API endpoint
# url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={API_KEY}"

# # Prepare the request body
# data = {
#     "contents": [
#         {
#             "parts": [
#                 {
#                     "text": "What is the capital of France?"
#                 }
#             ]
#         }
#     ]
# }

# # Make the API request
# response = requests.post(url, json=data)

# # Parse and print the response
# if response.status_code == 200:
#     result = response.json()
#     answer = result['candidates'][0]['content']['parts'][0]['text']
#     print(answer)
# else:
#     print(f"Error: {response.status_code}")
#     print(response.text)



import requests
import json

API_KEY = "AIzaSyAkZEhK4n-vPV5K8XR1QW3aCL41lY_cKU0"

# Use the model name from the list above (typically one of these)
url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-flash-latest:generateContent?key={API_KEY}"

data = {
    "contents": [
        {
            "parts": [
                {"text": f"{diff}\n\nIdentify the intent of the change being made keep it very short and precise"}
            ]
        }
    ]
}

response = requests.post(url, json=data)

if response.status_code == 200:
    result = response.json()
    answer = result['candidates'][0]['content']['parts'][0]['text']
    print(answer)
else:
    print(f"Error: {response.status_code}\n{response.text}")


# import requests

# API_KEY = "AIzaSyAkZEhK4n-vPV5K8XR1QW3aCL41lY_cKU0"

# url = f"https://generativelanguage.googleapis.com/v1beta/models?key={API_KEY}"

# response = requests.get(url)

# if response.status_code == 200:
#     result = response.json()
#     print("Available models:")
#     for model in result.get('models', []):
#         print(f"- {model['name']}")
# else:
#     print(f"Error: {response.status_code}")
#     print(response.text)
