Siap Kak Zainal! ✅
Update 2 hal:
1. Cek tagihan -> arahkan ke link https://wiku.app/member/223825251
2. Jam aktif bot -> *22.00 - 07.00 WITA*
Ini *KODE FULL FINAL - SIAP COPY PASTE:*
from flask import Flask, request, jsonify
from groq import Groq
import requests
import os
from datetime import datetime
from zoneinfo import ZoneInfo

app = Flask(__name__)
client = Groq(api_key=os.environ.get("GROQ_API_KEY"))
API_CO_KEY = os.environ.get("API_CO_ID_KEY")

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
    # Aktif 22,23,0,1,2,3,4,5,6
    return hour >= 22 or hour < 7

@app.route('/')
def home():
    return "<h1>AraNet AI Active 22:00-07:00 WITA ✅</h1>"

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
            print("BOT OFF - Diluar jam 22-07")
            return jsonify({"status":"off-hours"}), 200

        text_clean = str(text).strip().lower()
        print(f"PARSE -> {phone}: {text_clean}")
        reply = ""

        if text_clean in ["halo", "hello", "hi", "hai", "pagi", "siang", "malam", "menu", "start", "ara", "0", "kembali"]:
            reply = MENU_UTAMA

        elif text_clean == "1":
            reply = """Untuk cek tagihan & bayar Kak 📄

Silakan cek langsung di link resmi pembayaran AraNet ya Kak:

👉 *https://wiku.app/member/223825251*

Di link tersebut Kakak bisa:
✅ Cek status pembayaran
✅ Lihat jumlah tagihan
✅ Lakukan pembayaran langsung

Cukup buka link: https://wiku.app/member/223825251, masukkan ID Pelanggan Kakak atau klik Linkg yg ada pada pesan tagihan ya.

Jika kesulitan buka link, kirim *ID Pelanggan* nya, nanti ARA bantu cek.

Ketik *0* atau *MENU* untuk kembali ke menu awal."""

        elif text_clean == "2":
            reply = """Baik Kak, maaf atas kendalanya 🙏

Sebelum restart, coba ARA tanya dulu ya:

*Apakah ada LAMPU MERAH yang menyala di modem Kak?* 🔴

Cek lampu yang tulisan *LOS / PON* ya Kak.

*JIKA ADA LAMPU MERAH:*
⛔ JANGAN di restart dulu Kak!
Itu tandanya ada *kabel yang putus / terputus*.
Harus langsung ditangani Teknisi.
Ketik *TEKNISI* / kirim alamat lengkap ya Kak.

*JIKA TIDAK ADA LAMPU MERAH:*
Silakan restart modem:
1️⃣ *Cabut adaptor / colokan hitam* di belakang modem
2️⃣ Tunggu 10 detik
3️⃣ *Colok kembali*
4️⃣ Tunggu sampai lampu *Internet* nyala hijau

Ketik *0* atau *MENU* untuk kembali."""

        elif text_clean == "3":
            reply = """Untuk pasang baru AraNet Kak 📶
Boleh kirim:
- Alamat lengkap + Foto Rumah
- Shareloc
Nanti tim cek coverage dulu ya.

Ketik *0* atau *MENU* untuk kembali."""

        elif text_clean == "4":
            reply = """Baik Kak, akan ARA hubungkan ke CS kami 🙏

Saat ini ARA jaga malam (22.00-07.00).
Admin/CS akan merespon jam 08.00 WITA ya Kak.

Ketik *0* atau *MENU* untuk kembali."""

        else:
            reply = """Halo Kak, ini *ARA Bot Malam* 🙏 (22.00-07.00 WITA)

Untuk pertanyaan tersebut, akan ARA catat. Admin/CS kami akan merespon pagi jam 08.00 ya Kak.

Atau ketik *MENU* untuk lihat pilihan layanan."""

        url = "https://chat.api.co.id/api/v1/public/messages/send"
        headers = {"Authorization": f"Bearer {API_CO_KEY}", "Content-Type": "application/json"}
        payload = {"phone_number": phone, "channel": "whatsapp", "message_type": "text", "content": reply}
        r = requests.post(url, headers=headers, json=payload, timeout=20)
        print(f"SEND {r.status_code}: {r.text[:300]}")

    except Exception as e:
        print(f"ERROR {e}")
    return jsonify({"status":"ok"}), 200
*Sudah sesuai Kak Zainal?*
✅ Tagihan -> Link http://wiku.app
✅ Jam aktif -> 22.00 - 07.00 WITA
✅ Lampu merah -> Kabel putus -> Teknisi
Langsung copy paste ya Kak! Hapus semua code lama -> Paste yang baru -> Commit!
