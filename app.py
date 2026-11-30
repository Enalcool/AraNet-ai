from flask import Flask, request, jsonify
from groq import Groq
import os

app = Flask(__name__)
client = Groq(api_key=os.environ.get("GROQ_API_KEY"))

@app.route("/")
def home():
    return "AraNet-ai by Enalcool is Running!"

@app.route("/chat", methods=["POST"])
def chat():
    data = request.json
    user_message = data.get("message", "")
    completion = client.chat.completions.create(
        model="llama-3.1-8b-instant",
        messages=[
            {"role": "system", "content": "Kamu adalah AraNet-ai, asisten cerdas buatan oleh Enalcool. Jawab ramah dan membantu."},
            {"role": "user", "content": user_message}
        ]
    )
    return jsonify({"reply": completion.choices[0].message.content})

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000)
