from flask import Flask, request, jsonify
from groq import Groq
import requests
import os
import re
from datetime import datetime
from zoneinfo import ZoneInfo

app = Flask(__name__)
# Cek key ada atau tidak
GROQ_KEY = os.environ.get("GROQ_API_KEY")
if GROQ_KEY:
    client = Groq(api_key=GROQ_KEY)
    print(f"GROQ KEY OK: {GROQ_KEY[:10]}...")
else:
    client = None
    print("!!! GROQ_API_KEY TIDAK ADA DI RENDER !!!")

API_CO_KEY = os.environ.get("API_CO_ID_KEY")
CHAT_MEMORY = {}
NAMA_CUSTOMER = {}

MENU_UTAMA = """Halo Kak! 👋 Selamat datang di AraNet
by PT. Nurul Nisyah Network 🙏

Ada yang bisa ARA bantu?

*Ketik angka:*
1️⃣ Cek Tagihan & Bayar
2️⃣ Lapor Gangguan / Lemot
3️⃣ Info Pasang Baru
4️⃣ Bicara dengan CS

Balas angka nya ya Kak!"""

def is_bot_active():
    now = datetime.now(ZoneInfo("Asia/Makassar"))
    hour = now.hour
    return hour >= 19 or hour < 8

def cari_nama(pesan):
    # Support "sy", "saya", "aku", "nama sy enal"
    pesan_lower = pesan.lower()
    # ganti sy -> saya biar kebaca
    pesan_lower = pesan_lower.replace(" sy ", " saya ").replace(" sy ", " saya ")
    pola = r"(?:nama saya|nama sy|namaku|nama ku|halo saya|halo sy|saya|aku)\s+([a-z]{3,20})"
    m = re.search(pola, pesan_lower, re.IGNORECASE)
    if m:
        nama = m.group(1).strip().title()
        if nama.lower() not in ["mau","lagi","dari","sudah","belum","enal","kak","min","bos","bro"]:
            return nama
    # Jika pesan cuma "enal" saja setelah halo, ambil kata terakhir
    if "halo" in pesan_lower:
        kata = pesan_lower.replace("halo","").strip().split()
        if kata and len(kata[-1]) >=3:
            return kata[-1].title()
    return None

def tanya_ai(phone, pesan_customer):
    if not client:
        return None # Key tidak ada

    nama_baru = cari_nama(pesan_customer)
    if nama_baru:
        NAMA_CUSTOMER[phone] = nama_baru
        print(f"NAMA TERDETEKSI: {nama_baru}")
    
    nama = NAMA_CUSTOMER.get(phone, "")
    sapaan = f"Kak {nama}" if nama else "Kak"
    riwayat = CHAT_MEMORY.get(phone, [])
    
    messages = [
        {"role": "system", "content": f"""Kamu adalah ARA, CS WhatsApp AraNet by PT Nurul Nisyah Network. Kamu ramah, pakai sapaan {sapaan}.
Aturan:
- Tagihan: arahkan ke link https://wiku.app/member/223825251 , suruh masukkan ID Pelanggan dan Password, jika lupa suruh minta ke Admin.
- Gangguan: Tanya lampu merah LOS/PON. Merah = kabel putus jangan restart, panggil teknisi. Tidak merah = restart cabut adaptor 10 detik.
- Pasang baru: minta alamat + patokan + shareloc.
- Jam jaga 19.00-08.00 WITA.
- Jawab singkat 3-5 baris seperti CS manusia WhatsApp. Ingat percakapan sebelumnya.
- Jika tahu nama {nama}, panggil terus. Jika belum tahu nama, tanya nama dengan sopan 1x.
- Jangan bilang kamu AI Groq."""}
    ]
    messages.extend(riwayat[-6:])
    messages.append({"role": "user", "content": pesan_customer})

    try:
        completion = client.chat.completions.create(
            model="llama-3.1-8b-instant", # Model paling cepat & stabil
            messages=messages,
            temperature=0.6,
            max_tokens=350
        )
        jawaban = completion.choices[0].message.content
        riwayat.append({"role": "user", "content": pesan_customer})
        riwayat.append({"role": "assistant", "content": jawaban})
        CHAT_MEMORY[phone] = riwayat[-10:]
        return jawaban
    except Exception as e:
        print(f"AI ERROR: {e}")
        return None

@app.route('/')
def home():
    status_key = "ADA ✅" if GROQ_KEY else "TIDAK ADA ❌"
    return f"<h1>AraNet AI Active 19:00-08:00 WITA - GROQ KEY: {status_key}</h1>"

@app.route('/webhook', methods=['GET','POST'])
def webhook():
    if request.method == 'GET':
        return request.args.get('hub.challenge') or request.args.get('challenge') or "ok", 200
    try:
        data = request.get_json(force=True)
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

        if not is_bot_active():
            return jsonify({"status":"off-hours"}), 200

        text_clean = str(text).strip().lower()
        reply = ""
        nama = NAMA_CUSTOMER.get(phone, "")

        # MENU - harus exact angka saja
        if text_clean in ["menu","start","ara","0","kembali"]:
            reply = MENU_UTAMA
        elif text_clean in ["1","2","3","4","halo","hai","hi"]:
            if text_clean == "1":
                reply = """Untuk cek tagihan & bayar Kak 📄

https://wiku.app/member/223825251

Masukkan ID Pelanggan dan Password, Jika Belum Punya/atau Lupa Segera minta ke Admin ya kak .

Ketik 0 atau MENU untuk kembali."""
            elif text_clean == "2":
                reply = "Baik Kak, *Apakah ada LAMPU MERAH LOS/PON di modem Kak?* 🔴"
            elif text_clean == "3":
                reply = "Untuk pasang baru Kak 📶 Boleh kirim Alamat lengkap + Patokan + Shareloc ya."
            elif text_clean == "4":
                reply = "Baik Kak, akan ARA hubungkan ke CS kami 🙏 CS akan respon jam 08.00 WITA."
            else:
                if nama:
                    reply = f"Halo Kak {nama}! 👋 Ada yang bisa ARA bantu? Ketik MENU ya."
                else:
                    reply = MENU_UTAMA
        else:
            # SEMUA PESAN PANJANG SEPERTI "halo sy enal" -> LANGSUNG KE AI
            ai_reply = tanya_ai(phone, text)
            if ai_reply:
                reply = ai_reply
            else:
                # Kalau AI gagal karena KEY tidak ada, beri tahu jujur
                if not client:
                    reply = f"Halo Kak {cari_nama(text) or ''}! 👋\nMaaf Kak, sistem AI ARA lagi maintenance (API Key belum terpasang).\n\nUntuk cek tagihan silakan ke:\nhttps://wiku.app/member/223825251\n\nAtau ketik MENU ya Kak."
                else:
                    reply = "Halo Kak, ini ARA 🙏 Pesan Kakak sudah ARA catat. Admin akan merespon jam 08.00 WITA ya. Ketik MENU untuk layanan."

        url = "https://chat.api.co.id/api/v1/public/messages/send"
        headers = {"Authorization": f"Bearer {API_CO_KEY}", "Content-Type": "application/json"}
        payload = {"phone_number": phone, "channel": "whatsapp", "message_type": "text", "content": reply}
        r = requests.post(url, headers=headers, json=payload, timeout=20)
        print(f"SEND {r.status_code}")

    except Exception as e:
        print(f"ERROR {e}")
    return jsonify({"status":"ok"}), 200
