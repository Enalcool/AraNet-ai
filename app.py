from flask import Flask, request, jsonify
from groq import Groq
import requests
import os

app = Flask(__name__)
client = Groq(api_key=os.environ.get("GROQ_API_KEY"))
API_CO_KEY = os.environ.get("API_CO_ID_KEY")

@app.route('/')
def home():
    return "<h1>AraNet AI Active ✅ Final Fix</h1>"

@app.route('/webhook', methods=['GET','POST'])
def webhook():
    if request.method == 'GET':
        return request.args.get('hub.challenge') or request.args.get('challenge') or "ok", 200

    try:
        data = request.get_json(force=True)
        print(f"WEBHOOK: {data}")

        phone = None
        text = None

        # Parse format Api.co.id v2 - sesuai log kamu
        if isinstance(data, dict) and 'data' in data:
            d = data['data']
            phone = d.get('customer_phone') or d.get('from')
            # content bisa string atau object
            content = d.get('content')
            txt_obj = d.get('text')
            
            if isinstance(txt_obj, dict):
                text = txt_obj.get('body') or txt_obj.get('text')
            elif isinstance(content, str):
                text = content
            else:
                text = d.get('content') or d.get('text')

            # Fallback untuk format text: {'body': 'Halo'}
            if not text and isinstance(d.get('text'), dict):
                text = d['text'].get('body')

        # Fallback lain
        if not phone:
            phone = data.get('from') or data.get('customer_phone')
        if not text:
            text = data.get('content') or data.get('text') or data.get('message')

        print(f"PARSE -> Phone: {phone} | Text: {text}")

        if not phone or not text:
            return jsonify({"status":"ok, but no parse"}), 200

        # AI Reply
        ai_text = "Halo Kak! Saya AraNet AI 🙏 Paket internet 50rb/bulan, butuh bantuan?"
        try:
            completion = client.chat.completions.create(
                model="llama3-8b-8192",
                messages=[
                    {"role":"system","content":"Kamu adalah CS AraNet AI, provider wifi di Enrekang, Sulawesi Selatan. Ramah, singkat, jualan paket wifi, bahasa Indonesia santai."},
                    {"role":"user","content": str(text)}
                ],
                max_tokens=300
            )
            ai_text = completion.choices[0].message.content
        except Exception as e:
            print(f"Groq error: {e}")

        print(f"KIRIM BALIK -> {phone}: {ai_text}")

        # KIRIM SESUAI DOKS RESMI API.CO.ID
        url = "https://chat.api.co.id/api/v1/public/messages/send"
        headers = {
            "Authorization": f"Bearer {API_CO_KEY}",
            "Content-Type": "application/json"
        }
        payload = {
            "phone_number": phone,
            "channel": "whatsapp",
            "message_type": "text",
            "content": ai_text[:4000]
        }

        r = requests.post(url, headers=headers, json=payload, timeout=20)
        print(f"RESULT SEND: {r.status_code} - {r.text[:500]}")

    except Exception as e:
        print(f"ERROR: {e}")

    return jsonify({"status":"ok"}), 200

if __name__ == "__main__":
    app.run()
