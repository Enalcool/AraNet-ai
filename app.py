from flask import Flask, request, jsonify
from groq import Groq
import requests
import os

app = Flask(__name__)
client = Groq(api_key=os.environ.get("GROQ_API_KEY"))

# --- CONFIG BARU API.CO.ID ---
API_CO_KEY = os.environ.get("API_CO_ID_KEY")  # Nanti kita isi di Render
API_CO_URL = "https://chat.api.co.id/api/v1/public/messages/send"

HTML = """
<!DOCTYPE html><html><head>
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>AraNet AI</title></head>
<body><h1>AraNet AI Active ✅</h1><p>Webhook ready</p></body></html>
"""

@app.route('/')
def home():
    return HTML

@app.route('/webhook', methods=['GET', 'POST'])
def webhook():
    if request.method == 'GET':
        # Untuk verifikasi awal Api.co.id
        return request.args.get('hub.challenge') or request.args.get('challenge') or "ok", 200

    # POST - Ada pesan masuk
    try:
        data = request.get_json(force=True)
        print("WEBHOOK DATA:", data) # Biar kelihatan di Logs Render

        # --- Coba ambil nomor & pesan dari format Api.co.id ---
        phone = None
        text = None

        # Format 1: Api.co.id terbaru
        if isinstance(data, dict):
            # Contoh: {"phone_number": "62...", "message": "halo", "from": "..."}
            phone = data.get("from") or data.get("phone_number") or data.get("sender") or data.get("wa_id")
            text = data.get("text") or data.get("message") or data.get("body")

            # Format Meta / WABA (object -> entry -> changes)
            if not phone and "entry" in data:
                try:
                    entry = data["entry"][0]["changes"][0]["value"]
                    phone = entry["messages"][0]["from"]
                    text = entry["messages"][0]["text"]["body"]
                except:
                    pass
            
            # Format Api.co.id chat
            if "data" in data and isinstance(data["data"], dict):
                d = data["data"]
                phone = d.get("from") or phone
                text = d.get("message") or text

        if not phone or not text:
            print("Gagal parse, data tidak lengkap")
            return jsonify({"status":"ok"}), 200

        print(f"Pesan dari {phone}: {text}")

        # --- PANGGIL AI GROQ ---
        ai_reply = "Halo Kak! Saya AraNet AI, ada yang bisa saya bantu? 🙏"
        try:
            chat = client.chat.completions.create(
                model="llama3-8b-8192",
                messages=[
                    {"role":"system","content":"Kamu adalah customer service AraNet AI, ramah, singkat, membantu jualan internet."},
                    {"role":"user","content": text}
                ],
                max_tokens=200
            )
            ai_reply = chat.choices[0].message.content
        except Exception as e:
            print("Groq Error:", e)

        # --- KIRIM BALASAN LEWAT API.CO.ID ---
        headers = {
            "Authorization": f"Bearer {API_CO_KEY}",
            "Content-Type": "application/json"
        }
        payload = {
            "phone_number": phone,
            "channel": "whatsapp",
            "message_type": "text",
            "content": ai_reply
        }
        print("Kirim payload:", payload)
        r = requests.post(API_CO_URL, headers=headers, json=payload, timeout=15)
        print("Hasil kirim:", r.status_code, r.text)

    except Exception as e:
        print("ERROR webhook:", e)

    return jsonify({"status":"ok"}), 200

if __name__ == "__main__":
    app.run()
