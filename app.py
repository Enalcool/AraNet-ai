from flask import Flask, request, jsonify
from groq import Groq
import requests
import os
import re
from datetime import datetime
from zoneinfo import ZoneInfo

app = Flask(__name__)
client = Groq(api_key=os.environ.get("GROQ_API_KEY"))
API_CO_KEY = os.environ.get("API_CO_ID_KEY")

# MEMORY - Ingat chat per nomor HP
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
    # Cari "nama saya Budi" / "saya Budi" / "aku Budi"
    pola = r"(?:nama saya|nama ku|namaku|saya|aku)\s+([A-Z][a-z]+(?:\s[A-Z][a-z]+)?)"
    m = re.search(pola, pesan, re.IGNORECASE)
    if m:
        nama = m.group(1).strip().title()
        # Hindari kata yg bukan nama
        if nama.lower() not in ["mau", "lagi", "dari", "sudah", "belum"]:
            return nama
    return None

def tanya_ai(phone, pesan_customer):
    # 1. Cek & simpan nama
    nama_baru = cari_nama(pesan_customer)
    if nama_baru:
        NAMA_CUSTOMER[phone] = nama_baru
    
    nama = NAMA_CUSTOMER.get(phone, "")
    sapaan = f"Kak {nama}" if nama else "Kak"

    # 2. Ambil riwayat chat
    riwayat = CHAT_MEMORY.get(phone, [])
    
    # 3. Siapkan pesan untuk AI
    messages = [
        {"role": "system", "content": f"""Kamu adalah ARA, CS WhatsApp AraNet by PT Nurul Nisyah Network. Ramah, sopan, pakai sapaan {sapaan}, pakai emoji secukupnya.
Kamu INGAT nama customer dan percakapan sebelumnya. Jangan tanya hal yang sudah ditanyakan. Lanjutkan percakapan secara natural seperti manusia.

Aturan AraNet:
- Cek tagihan: arahkan ke link https://wiku.app/member/223825251 , suruh masukkan ID Pelanggan dan Password. Jika belum punya/lupa, suruh minta ke Admin.
- Gangguan: Tanya dulu apakah ada LAMPU MERAH LOS/PON di modem. Jika ada lampu merah = kabel putus, JANGAN restart, langsung teknisi. Jika tidak ada = suruh restart modem cabut adaptor 10 detik colok lagi.
- Pasang baru: minta alamat lengkap + patokan + shareloc untuk cek coverage.
- Jam jaga kamu 19.00-08.00 WITA. Admin manusia balas jam 08.00.
- Jawab singkat, jelas, seperti CS manusia di WhatsApp. Maksimal 4-5 baris. Jangan bertele-tele.
- Jika customer sudah kasih nama, panggil namanya. Jika belum, tanya namanya sekali saja secara halus.
- Jangan pernah bilang kamu AI Groq / Meta / robot. Kamu adalah ARA."""}
    ]
    # Masukkan 8 chat terakhir biar ingat
    messages.extend(riwayat[-8:])
    messages.append({"role": "user", "content": pesan_customer})

    try:
        completion = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=messages,
            temperature=0.7,
            max_tokens=400
        )
        jawaban = completion.choices[0].message.content
        # Simpan ke memory
        riwayat.append({"role": "user", "content": pesan_customer})
        riwayat.append({"role": "assistant", "content": jawaban})
        CHAT_MEMORY[phone] = riwayat[-12:]  # Simpan 12 chat terakhir saja
        return jawaban
    except Exception as e:
        print(f"AI ERROR {e}")
        return None

@app.route('/')
def home():
    return "<h1>AraNet AI + Memory Active 19:00-08:00 WITA ✅</h1>"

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
            print("BOT OFF - Diluar jam 19-08")
            return jsonify({"status":"off-hours"}), 200

        text_clean = str(text).strip().lower()
        reply = ""
        nama = NAMA_CUSTOMER.get(phone, "")

        if text_clean in ["halo", "hello", "hi", "hai", "pagi", "siang", "malam", "menu", "start", "ara", "0", "kembali"]:
            if nama:
                reply = f"Halo Kak {nama}! 👋 Selamat datang lagi di AraNet 🙏\n\nAda yang bisa ARA bantu?\n\n*Ketik angka:*\n1️⃣ Cek Tagihan & Bayar\n2️⃣ Lapor Gangguan / Lemot\n3️⃣ Info Pasang Baru\n4️⃣ Bicara dengan CS"
            else:
                reply = MENU_UTAMA

        elif text_clean == "1":
            reply = """Untuk cek tagihan & bayar Kak 📄

Silakan cek langsung di link resmi pembayaran AraNet ya Kak:

https://wiku.app/member/223825251

Cukup buka link nya, masukkan ID Pelanggan dan Password, Jika Belum Punya/atau Lupa Segera minta ke Admin ya kak .

Ketik 0 atau MENU untuk kembali."""

        elif text_clean == "2":
            # Tetap simpan ke memory biar AI ingat
            CHAT_MEMORY.setdefault(phone, []).append({"role": "user", "content": text})
            reply = """Baik Kak, maaf atas kendalanya 🙏

*Apakah ada LAMPU MERAH yang menyala di modem Kak?* 🔴
Cek lampu yang tulisan *LOS / PON* ya Kak.

*JIKA ADA LAMPU MERAH:*
⛔ JANGAN di restart dulu Kak! Itu tandanya kabel putus.

*JIKA TIDAK ADA:*
Silakan restart modem: Cabut adaptor 10 detik, colok kembali.

Ketik 0 atau MENU untuk kembali."""
            CHAT_MEMORY[phone].append({"role": "assistant", "content": reply})

        elif text_clean == "3":
            reply = """Untuk pasang baru AraNet Kak 📶
Boleh kirim:
- Alamat lengkap + Foto Rumah
- Shareloc
Nanti tim cek coverage dulu ya.
Ketik 0 atau MENU untuk kembali."""

        elif text_clean == "4":
            reply = """Baik Kak, akan ARA hubungkan ke CS kami 🙏
Saat ini ARA jaga malam (19.00-08.00).
Admin/CS akan merespon jam 08.00 WITA ya Kak.
Ketik 0 atau MENU untuk kembali."""

        else:
            # PESAN BEBAS -> AI + MEMORY
            ai_reply = tanya_ai(phone, text)
            if ai_reply:
                reply = ai_reply
            else:
                reply = """Halo Kak, ini *ARA Bot Malam* 🙏 (19.00-08.00 WITA)
Pesan Kakak sudah ARA catat. Admin/CS kami akan merespon pagi jam 08.00 ya Kak.
Atau ketik MENU untuk lihat pilihan layanan."""

        url = "https://chat.api.co.id/api/v1/public/messages/send"
        headers = {"Authorization": f"Bearer {API_CO_KEY}", "Content-Type": "application/json"}
        payload = {"phone_number": phone, "channel": "whatsapp", "message_type": "text", "content": reply}
        r = requests.post(url, headers=headers, json=payload, timeout=20)
        print(f"SEND {r.status_code}: {r.text[:300]}")

    except Exception as e:
        print(f"ERROR {e}")
    return jsonify({"status":"ok"}), 200
