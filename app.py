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
1️⃣ Cek Tagihan
2️⃣ Lapor Gangguan / Lemot
3️⃣ Info Pasang Baru
4️⃣ Bicara dengan CS

Balas angka nya ya Kak!"""

def is_bot_active():
    # WITA = Asia/Makassar UTC+8
    now = datetime.now(ZoneInfo("Asia/Makassar"))
    hour = now.hour
    # Aktif 22,23,0,1,2,3,4,5
    return hour >= 22 or hour < 6

@app.route('/')
def home():
    return "<h1>AraNet AI Menu Active (22:00-06:00 WITA) ✅</h1>"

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

        # CEK JAM AKTIF
        if not is_bot_active():
            print("BOT OFF - Jam kerja admin, tidak balas")
            # Bot tidak balas, biarkan admin yang handle manual
            return jsonify({"status":"off-hours"}), 200

        text_clean = str(text).strip().lower()
        print(f"PARSE -> {phone}: {text_clean}")
        reply = ""

        if text_clean in ["halo", "hello", "hi", "hai", "pagi", "siang", "malam", "menu", "start", "ara", "0", "kembali"]:
            reply = MENU_UTAMA

        elif text_clean == "1":
            reply = """Untuk cek tagihan Kak 📄

Silakan cek *pesan tagihan* yang dikirim otomatis oleh *Billing System AraNet* setiap awal bulan ya Kak.

Di dalam pesan tersebut sudah ada:
✅ Jumlah tagihan
✅ Tanggal jatuh tempo
✅ *Tautan/link* untuk melihat rincian & cara bayar

Coba Kakak scroll chat ke atas, cari pesan dari AraNet Billing.

Jika tidak ketemu pesan tagihannya, kirim *ID Pelanggan* nya ya Kak.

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

Ketik *TEKNISI* / kirim alamat lengkap, nanti ARA teruskan ke Teknisi.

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
- Alamat lengkap + Patokan
- Shareloc
Nanti tim cek coverage dulu ya.

Ketik *0* atau *MENU* untuk kembali."""

        elif text_clean == "4":
            reply = """Baik Kak, akan ARA hubungkan ke CS kami 🙏
Jam kerja CS: 08.00-21.00 WITA

Silakan tunggu, admin kami akan segera merespon besok pagi ya Kak (saat ini malam).

Ketik *0* atau *MENU* untuk kembali."""

        else:
            reply = """Halo Kak, ini *ARA Bot Malam* 🙏 (22.00-06.00 WITA)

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
