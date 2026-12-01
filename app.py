from flask import Flask, request, jsonify
from groq import Groq
import requests
import os

app = Flask(__name__)
client = Groq(api_key=os.environ.get("GROQ_API_KEY"))
API_CO_KEY = os.environ.get("API_CO_ID_KEY")

# --- MENU TEKS ---
MENU_UTAMA = """Halo Kak! 👋 Selamat datang di AraNet
by PT. Nurul Nisyah Network 🙏

Ada yang bisa ARA bantu?

*Ketik angka:*
1️⃣ Cek Tagihan
2️⃣ Lapor Gangguan / Lemot
3️⃣ Info Pasang Baru
4️⃣ Bicara dengan CS

Balas angka nya ya Kak!"""

@app.route('/')
def home():
    return "<h1>AraNet AI Menu Active ✅</h1>"

@app.route('/webhook', methods=['GET','POST'])
def webhook():
    if request.method == 'GET':
        return request.args.get('hub.challenge') or request.args.get('challenge') or "ok", 200

    try:
        data = request.get_json(force=True)
        print(f"WEBHOOK: {data}")

        phone = None
        text = None

        if isinstance(data, dict) and 'data' in data:
            d = data['data']
            phone = d.get('customer_phone') or d.get('from')
            txt_obj = d.get('text')
            if isinstance(txt_obj, dict):
                text = txt_obj.get('body')
            else:
                text = d.get('content') or txt_obj

        if not phone or not text:
            return jsonify({"status":"ok"}), 200

        text_clean = str(text).strip().lower()
        print(f"PARSE -> {phone}: {text_clean}")

        # --- LOGIKA MENU INTERAKTIF ---
        reply = ""

        if text_clean in ["halo", "hello", "hi", "hai", "pagi", "siang", "malam", "menu", "start"]:
            reply = MENU_UTAMA
        
        elif text_clean == "1":
            reply = "Siap Kak! Untuk cek tagihan, boleh kirim *ID Pelanggan 12 digit* nya? Contoh: 7310324811\nNanti ARA cek kan statusnya 🙏"
        
        elif text_clean == "2":
            reply = "Maaf ya Kak atas gangguannya 🙏\nBoleh info:\n1. Alamat lengkap\n2. Lampu modem nyala apa?\n3. Kirim foto modem nya Kak\nBiar ARA teruskan ke teknisi."
        
        elif text_clean == "3":
            reply = "Untuk pasang baru AraNet Kak 📶\nBoleh kirim:\n- Alamat lengkap + Patokan\n- Shareloc\nNanti tim cek coverage dulu ya."
        
        elif text_clean == "4":
            reply = "Baik Kak, akan ARA hubungkan ke CS kami.\nJam kerja CS: 08.00-21.00 WITA\nAtau langsung chat admin: wa.me/62822xxxx (ganti nomor admin kamu)\nID Pelanggan nya berapa Kak?"
        
        else:
            # Jika bukan angka menu, baru pakai AI tapi tetap interaktif, tidak jualan
            try:
                completion = client.chat.completions.create(
                    model="llama3-8b-8192",
                    messages=[
                        {"role":"system","content":"Kamu ARA, CS AraNet PT Nurul Nisyah Network. Ramah, singkat 1-2 kalimat, pakai Kak. Jangan ngarang harga/paket. Kalau tidak tau jawab: 'Boleh info ID Pelanggannya Kak?'. Tugas: bantu cek tagihan, gangguan, pasang baru. Jangan bahasa Inggris."},
                        {"role":"user","content": str(text)}
                    ],
                    max_tokens=200
                )
                reply = completion.choices[0].message.content + "\n\nKetik *MENU* untuk lihat pilihan lain."
            except Exception as e:
                print(f"Groq error {e}")
                reply = MENU_UTAMA

        # Kirim
        url = "https://chat.api.co.id/api/v1/public/messages/send"
        headers = {"Authorization": f"Bearer {API_CO_KEY}", "Content-Type": "application/json"}
        payload = {
            "phone_number": phone,
            "channel": "whatsapp",
            "message_type": "text",
            "content": reply
        }
        r = requests.post(url, headers=headers, json=payload, timeout=20)
        print(f"SEND {r.status_code}: {r.text[:300]}")

    except Exception as e:
        print(f"ERROR {e}")

    return jsonify({"status":"ok"}), 200
