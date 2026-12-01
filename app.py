from flask import Flask, request, jsonify
from groq import Groq
import requests
import os
import re
from datetime import datetime
from zoneinfo import ZoneInfo

app = Flask(__name__)

GROQ_KEY = os.environ.get("GROQ_API_KEY")
if GROQ_KEY:
    GROQ_KEY = GROQ_KEY.strip()
    client = Groq(api_key=GROQ_KEY)
else:
    client = None

API_CO_KEY = os.environ.get("API_CO_ID_KEY")
if API_CO_KEY:
    API_CO_KEY = API_CO_KEY.strip()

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
    return now.hour >= 19 or now.hour < 8

def cari_nama(pesan):
    p = pesan.lower().strip()
    p = re.sub(r'\bsy\b', 'saya', p)
    pola = r"(?:nama saya|nama saya adalah|namaku|nama ku|halo saya|hai saya|saya|aku)\s+([a-z]{3,20})"
    m = re.search(pola, p)
    if m:
        nama = m.group(1).title()
        if nama.lower() not in ["mau","lagi","dari","sudah","belum","kak","min","bos","bro","minta"]:
            return nama
    if "halo" in p:
        kata = p.replace("halo","").strip().split()
        if kata:
            return kata[-1].title()
    return None

def tanya_ai(phone, pesan_customer):
    if not client:
        return None
    nama_baru = cari_nama(pesan_customer)
    if nama_baru:
        NAMA_CUSTOMER[phone] = nama_baru
        print(f"NAMA TERDETEKSI: {nama_baru}")

    nama = NAMA_CUSTOMER.get(phone, "")
    sapaan = f"Kak {nama}" if nama else "Kak"
    riwayat = CHAT_MEMORY.get(phone, [])

    system_prompt = f"""Kamu adalah ARA, CS WhatsApp AraNet by PT Nurul Nisyah Network.
Kamu ramah, santai, pakai bahasa Indonesia campur logat Makassar.
Sapaan kamu ke user: {sapaan}. Nama user yang kamu ingat: {nama}.
Aturan:
- Tagihan: https://wiku.app/member/223825251 - suruh masukkan ID & Password
- Gangguan: Tanya lampu merah LOS/PON. Merah = kabel putus. Tidak merah = restart adaptor 10 detik.
- Pasang baru: minta alamat + patokan + shareloc
- Jam jaga 19.00-08.00 WITA
- Jawab singkat 2-4 baris saja, seperti chat WA manusia.
- Ingat nama user, panggil terus.
- Jangan bilang kamu AI Groq."""

    messages = [{"role":"system","content":system_prompt}]
    messages.extend(riwayat[-6:])
    messages.append({"role":"user","content":pesan_customer})

    try:
        completion = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=messages,
            temperature=0.7,
            max_tokens=300
        )
        jawaban = completion.choices[0].message.content
        riwayat.append({"role":"user","content":pesan_customer})
        riwayat.append({"role":"assistant","content":jawaban})
        CHAT_MEMORY[phone] = riwayat[-10:]
        return jawaban
    except Exception as e:
        print(f"AI ERROR: {e}")
        # Fallback model kedua kalau yang pertama gagal
        try:
            completion = client.chat.completions.create(
                model="llama-3.1-70b-versatile",
                messages=messages,
                temperature=0.7,
                max_tokens=300
            )
            jawaban = completion.choices[0].message.content
            riwayat.append({"role":"user","content":pesan_customer})
            riwayat.append({"role":"assistant","content":jawaban})
            CHAT_MEMORY[phone] = riwayat[-10:]
            return jawaban
        except Exception as e2:
            print(f"AI ERROR 2: {e2}")
            return None

@app.route('/')
def home():
    return f"Bot Active - GROQ: {'OK' if GROQ_KEY else 'NO KEY'}"

@app.route('/webhook', methods=['GET','POST'])
def webhook():
    if request.method == 'GET':
        return request.args.get('hub.challenge') or "ok", 200
    try:
        data = request.get_json(force=True)
        phone = None
        text = None
        if isinstance(data, dict) and 'data' in data:
            d = data['data']
            phone = d.get('customer_phone') or d.get('from')
            txt_obj = d.get('text')
            text = txt_obj.get('body') if isinstance(txt_obj, dict) else d.get('content') or txt_obj
        
        if not phone or not text: return jsonify({"status":"ok"}), 200
        if not is_bot_active(): return jsonify({"status":"off"}), 200

        text_clean = str(text).strip().lower()
        reply = ""
        nama = NAMA_CUSTOMER.get(phone, "")

        if text_clean in ["menu","start","ara","0","kembali"]:
            reply = MENU_UTAMA
        elif text_clean in ["1","2","3","4","halo","hai","hi"]:
            if text_clean=="1":
                reply = "Untuk cek tagihan & bayar Kak 📄\n\nhttps://wiku.app/member/223825251\n\nMasukkan ID Pelanggan dan Password ya.\nKetik 0 untuk kembali."
            elif text_clean=="2":
                reply = "Baik Kak, *Apakah ada LAMPU MERAH LOS/PON di modem Kak?* 🔴"
            elif text_clean=="3":
                reply = "Untuk pasang baru Kak 📶 Boleh kirim Alamat lengkap + Patokan + Shareloc ya."
            elif text_clean=="4":
                reply = "Baik Kak, akan ARA hubungkan ke CS kami 🙏 CS akan respon jam 08.00 WITA."
            else:
                reply = f"Halo {f'Kak {nama}' if nama else 'Kak'}! 👋 Ada yang bisa ARA bantu? Ketik MENU ya."
        else:
            ai_reply = tanya_ai(phone, text)
            reply = ai_reply if ai_reply else "Halo Kak, ini ARA 🙏 Pesan Kakak sudah ARA catat. Admin akan merespon jam 08.00 WITA ya. Ketik MENU."

        url = "https://chat.api.co.id/api/v1/public/messages/send"
        headers = {"Authorization": f"Bearer {API_CO_KEY}", "Content-Type": "application/json"}
        payload = {"phone_number": phone, "channel": "whatsapp", "message_type": "text", "content": reply}
        requests.post(url, headers=headers, json=payload, timeout=20)

    except Exception as e:
        print(f"ERROR {e}")
    return jsonify({"status":"ok"}), 200
