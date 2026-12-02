from flask import Flask, request, jsonify
from groq import Groq
import requests
import os
import re
from datetime import datetime
from zoneinfo import ZoneInfo

app = Flask(__name__)

GROQ_KEY = os.environ.get("GROQ_API_KEY","").strip()
client = Groq(api_key=GROQ_KEY) if GROQ_KEY else None
API_CO_KEY = os.environ.get("API_CO_ID_KEY","").strip()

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
    return True  # 24 JAM AKTIF

def cari_nama(pesan):
    p = pesan.lower().strip()
    p = re.sub(r'\bsy\b', 'saya', p)
    m = re.search(r"(?:nama saya|namaku|nama ku|halo saya|hai saya|saya|aku)\s+([a-z]{3,20})", p)
    if m:
        nama = m.group(1).title()
        if nama.lower() not in ["mau","lagi","dari","sudah","belum","kak","min","bos"]:
            return nama
    if "halo" in p:
        kata = p.replace("halo","").strip().split()
        if kata: return kata[-1].title()
    return None

def tanya_ai(phone, pesan_customer):
    if not client: return None
    nama_baru = cari_nama(pesan_customer)
    if nama_baru:
        NAMA_CUSTOMER[phone] = nama_baru

    nama = NAMA_CUSTOMER.get(phone, "")
    riwayat = CHAT_MEMORY.get(phone, [])

    system_prompt = f"""
Kamu adalah ARA, CS WhatsApp AraNet by PT Nurul Nisyah Network.
Nama user: {nama if nama else 'belum tau'}. Panggil Kak {nama} kalau ada nama.

SOP WAJIB - JANGAN LANGGAR:
1. TAGIHAN (kata: tagihan, bayar, wiku, bill): Baru boleh kasih link https://wiku.app/member/223825251 - bilang masukkan ID & Password.

2. GANGGUAN / LEMOT / LAMBAT / BUFFERING (kata: lemot, lambat, gangguan, lelet, putus, tidak konek, LOS):
   JANGAN PERNAH KASIH LINK TAGIHAN! Ikuti urutan ini:
   - Tanya: "Apakah ada lampu merah LOS/PON di modem Kak?"
   - Jika tidak merah: "Coba cabut adaptor modem 10 detik lalu colok lagi ya Kak, tunggu 2 menit"
   - Tanya: "Sudah coba tes di 1 HP dekat modem Kak?"
   - Jika masih: "Baik ARA catat, kirim ID Pelanggan ya Kak, nanti teknisi cek"

3. PASANG BARU / DAFTAR / PENDAFTARAN (kata: pasang, daftar, baru, pasang wifi, mau langganan):
   WAJIB MINTA INI SAJA (JANGAN MINTA PATOKAN):
   - Alamat lengkap
   - Shareloc
   - Foto depan rumah
   Contoh jawab: "Siap Kak, untuk pasang baru boleh kirim alamat lengkap + shareloc + foto depan rumah ya Kak 🏠 Biar tim cek coverage dulu"

4. GAYA BICARA: Singkat 2-4 baris saja, ramah, santai logat Makassar, kayak CS manusia.
"""

    messages = [{"role":"system","content":system_prompt}]
    messages.extend(riwayat[-8:])
    messages.append({"role":"user","content":pesan_customer})

    try:
        completion = client.chat.completions.create(
            model="openai/gpt-oss-20b",
            messages=messages,
            temperature=0.6,
            max_tokens=350
        )
        jawaban = completion.choices[0].message.content
        riwayat.append({"role":"user","content":pesan_customer})
        riwayat.append({"role":"assistant","content":jawaban})
        CHAT_MEMORY[phone] = riwayat[-12:]
        return jawaban
    except Exception as e:
        print(f"AI ERROR: {e}")
        return None

@app.route('/')
def home():
    return "Bot AraNet 24 Jam Active - Fix Lemot & Daftar"

@app.route('/webhook', methods=['GET','POST'])
def webhook():
    if request.method == 'GET':
        return request.args.get('hub.challenge') or "ok", 200
    try:
        data = request.get_json(force=True)
        phone = text = None
        if isinstance(data, dict) and 'data' in data:
            d = data['data']
            phone = d.get('customer_phone') or d.get('from')
            txt_obj = d.get('text')
            text = txt_obj.get('body') if isinstance(txt_obj, dict) else d.get('content') or txt_obj
        if not phone or not text: return jsonify({"status":"ok"}), 200

        text_clean = str(text).strip().lower()

        if text_clean in ["menu","start","ara","0","kembali"]:
            reply = MENU_UTAMA
        elif text_clean in ["1","2","3","4"]:
            if text_clean=="1":
                reply="Untuk cek tagihan & bayar Kak 📄\n\nhttps://wiku.app/member/223825251\nMasukkan ID & Password ya."
            elif text_clean=="2":
                reply="Baik Kak, untuk gangguan boleh tau *Apakah ada LAMPU MERAH LOS/PON di modem Kak?* 🔴"
            elif text_clean=="3":
                reply="Untuk pasang baru Kak 📶\nBoleh kirim Alamat lengkap + Shareloc + Foto depan rumah ya Kak 🏠\nBiar tim cek jaringan dulu."
            else:
                reply="Baik Kak, akan ARA hubungkan ke CS kami 🙏"
        else:
            ai_reply = tanya_ai(phone, text)
            reply = ai_reply if ai_reply else "Halo Kak, ini ARA 🙏"

        url = "https://chat.api.co.id/api/v1/public/messages/send"
        headers = {"Authorization": f"Bearer {API_CO_KEY}", "Content-Type": "application/json"}
        payload = {"phone_number": phone, "channel": "whatsapp", "message_type": "text", "content": reply}
        requests.post(url, headers=headers, json=payload, timeout=20)

    except Exception as e:
        print(f"ERROR {e}")
    return jsonify({"status":"ok"}), 200
