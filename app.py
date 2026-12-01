from flask import Flask, request, jsonify
from groq import Groq
import requests
import os

app = Flask(__name__)
client = Groq(api_key=os.environ.get("GROQ_API_KEY"))
API_CO_KEY = os.environ.get("API_CO_ID_KEY")

HTML = "<h1>AraNet AI Active ✅ - Fixed Parser</h1>"

@app.route('/')
def home():
    return HTML

@app.route('/webhook', methods=['GET','POST'])
def webhook():
    if request.method == 'GET':
        return request.args.get('hub.challenge') or request.args.get('challenge') or "ok", 200

    try:
        data = request.get_json(force=True)
        print(f"WEBHOOK DATA: {data}")

        # --- PARSER BARU SESUAI FOTO KAMU ---
        phone = None
        text = None

        if isinstance(data, dict):
            # Format Api.co.id v2
            if 'data' in data and isinstance(data['data'], dict):
                d = data['data']
                phone = d.get('customer_phone') or d.get('from') or d.get('customer_phone')
                text = d.get('content') or d.get('text')
                if isinstance(text, dict):
                    text = text.get('body') or text.get('content')
                if isinstance(d.get('text'), dict):
                    text = d.get('text', {}).get('body') or text

            # Fallback format lain
            if not phone:
                phone = data.get('from') or data.get('customer_phone')
            if not text:
                text = data.get('content') or data.get('text') or data.get('message')

        print(f"HASIL PARSE -> phone: {phone}, text: {text}")

        if not phone or not text:
            print("Gagal parse, data tidak lengkap")
            return jsonify({"status":"ok"}), 200

        # --- AI REPLY ---
        ai_reply = "Halo Kak! Saya AraNet AI 🙏 Ada yang bisa dibantu soal internet AraNet?"
        try:
            chat = client.chat.completions.create(
                model="llama3-8b-8192",
                messages=[
                    {"role":"system","content":"Kamu CS AraNet AI, provider wifi di Enrekang. Ramah, singkat, pakai bahasa Indonesia, bantu jualan."},
                    {"role":"user","content": str(text)}
                ],
                max_tokens=250
            )
            ai_reply = chat.choices[0].message.content
        except Exception as e:
            print(f"Groq Error: {e}")

        print(f"Kirim balik ke {phone}: {ai_reply}")

        # --- KIRIM VIA API.CO.ID ---
        # Coba 2 endpoint yang mungkin
        headers = {
            "Authorization": f"Bearer {API_CO_KEY}",
            "Content-Type": "application/json",
            "Accept": "application/json"
        }
        
        # Endpoint 1 - yang di docs baru
        payloads_to_try = [
            {
                "url": "https://api.co.id/api/v1/whatsapp/send",
                "payload": {"phone": phone, "message": ai_reply, "type": "text"}
            },
            {
                "url": "https://chat.api.co.id/api/v1/public/messages/send",
                "payload": {"phone_number": phone, "channel": "whatsapp", "message_type": "text", "content": ai_reply}
            },
            {
                "url": "https://crm.api.co.id/api/whatsapp/send",
                "payload": {"to": phone, "text": ai_reply}
            }
        ]

        for attempt in payloads_to_try:
            try:
                r = requests.post(attempt["url"], headers=headers, json=attempt["payload"], timeout=15)
                print(f"Coba {attempt['url']} -> {r.status_code} {r.text[:300]}")
                if r.status_code in [200,201]:
                    break
            except Exception as e:
                print(f"Gagal {attempt['url']}: {e}")

    except Exception as e:
        print(f"ERROR webhook: {e}")

    return jsonify({"status":"ok"}), 200

if __name__ == "__main__":
    app.run()
