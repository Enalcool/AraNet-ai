from flask import Flask, request, jsonify
from groq import Groq
import requests
import os
import re
import json
from datetime import datetime

app = Flask(__name__)
GROQ_KEY = os.environ.get("GROQ_API_KEY","").strip()
client = Groq(api_key=GROQ_KEY) if GROQ_KEY else None
API_CO_KEY = os.environ.get("API_CO_ID_KEY","").strip()

CHAT_MEMORY = {}
NAMA_CUSTOMER = {}
CHAT_STATE = {}

DISCLAIMER = "\n\n🤖 _ARA AI masih dalam proses belajar, jika ada yang kurang sesuai bisa langsung tanyakan ke Admin ya_ 🙏"

# ================== KAMUS SINGKATAN (CUMA UNTUK GANGGUAN) ==================
def normalize_text(pesan):
    p = pesan.lower().strip()
    # Fix paling sering pelanggan pakai
    p = p.replace("tdk ada", "tidak ada")
    p = p.replace("gak ada", "tidak ada")
    p = p.replace("ga ada", "tidak ada")
    p = p.replace("ndak ada", "tidak ada")
    p = p.replace("tak ada", "tidak ada")
    p = p.replace("tdk", "tidak")
    p = p.replace("gak", "tidak")
    p = p.replace("ga", "tidak")
    p = p.replace("ndak", "tidak")
    p = p.replace("buka huawai", "bukan huawei")
    p = p.replace("buka huawei", "bukan huawei")
    p = p.replace("huawai", "huawei")
    p = p.replace("huwai", "huawei")
    p = p.replace("paswot", "password")
    return p

def kirim_pesan(phone, text, buttons=None):
    url="https://chat.api.co.id/api/v1/public/messages/send"
    headers={"Authorization": f"Bearer {API_CO_KEY}", "Content-Type": "application/json"}
    if buttons:
        try:
            payload_interactive = {
                "phone_number": phone,
                "channel": "whatsapp",
                "message_type": "interactive",
                "content": {
                    "type": "button",
                    "body": {"text": text},
                    "footer": {"text": "Pilih salah satu 👇"},
                    "action": {"buttons": [{"type": "reply", "reply": {"id": b["id"], "title": b["title"][:20]}} for b in buttons]}
                }
            }
            r = requests.post(url, headers=headers, json=payload_interactive, timeout=20)
            if r.status_code in [200,201,202]:
                return True
        except:
            pass
        text_with_buttons = text + "\n\n"
        for i, b in enumerate(buttons, 1):
            text_with_buttons += f"{i}. {b['title']}\n"
        payload = {"phone_number": phone, "channel": "whatsapp", "message_type": "text", "content": text_with_buttons}
        requests.post(url, headers=headers, json=payload, timeout=20)
        return True
    else:
        payload = {"phone_number": phone, "channel": "whatsapp", "message_type": "text", "content": text}
        requests.post(url, headers=headers, json=payload, timeout=20)
        return True

def is_wifi_related(pesan):
    p = normalize_text(pesan)
    # WAJIB ADA: TDK ADA JANGAN DIANGGAP BUKAN WIFI
    if "tidak ada" in p or p.strip() in ["tidak","ada","tidak ada los","1","2","3","ya_huawei","bukan_huawei","paket_170","paket_200","paket_250","cek_tagihan","gangguan","pasang_baru","ganti_password","ada_merah","tidak_ada"]:
        return True
    keywords = ["wifi","internet","lemot","lambat","los","merah","pon","modem","router","sinyal","jaringan","password","ssid","huawei","zte","fiberhome","paket","harga","pasang","gangguan","putus","lampu","coverage","alamat","teknisi","aranet","id pelanggan","tagihan","wiku"]
    return any(kw in p for kw in keywords)

# ================== LOCKED - JANGAN DIUBAH - VERSI BAGUS V23 ==================
def get_huawei_guide(nama, typo_note=""):
    return f"""{typo_note}Oke siap Kak {nama}, modemnya *Huawei* ya 📶

Nih caranya:

1. Buka browser ketik *192.168.100.1*
2. Login:
   Username: *root*
   Password: *root1234*
   (huruf kecil semua ya)
3. Abis masuk, pilih menu *Advanced* di atas -> *WLAN* -> *2.4G Basic Network*
   -> Pilih *SSID Index 1* (wifi rumah Kak)
   -> ⚠️ *JANGAN pilih yang ada tulisan ARA.NET / Index 2, itu buat voucheran ya*
   -> Ganti *SSID Name* kalo mau ganti nama wifi
4. Masih di *Advanced -> WLAN* -> *2.4G Advanced Network* -> Pilih *Index 1* yang sama -> *WPA PreSharedKey* -> Ganti password baru minimal 8 huruf
5. Kalo ada 5G, ulangi langkah yang sama di *Advanced -> WLAN -> 5G Basic Network & 5G Advanced Network* -> Pilih *Index 1* (wifi rumah 5G) -> Ganti juga biar sama
6. Klik *Apply*, modem bakal restart sendiri

⚠️ *Ingat ya Kak, jangan ubah yang ada tulisan ARA.NET / Index 2*

Gimana Kak, berhasil?{DISCLAIMER}"""

def get_non_huawei_guide(nama, typo_note=""):
    return f"""{typo_note}Oke siap Kak {nama}, modemnya *selain Huawei (ZTE / Fiberhome / merek lain)* ya 📶

Nih caranya:

1. Buka browser ketik *192.168.1.1*
2. Login:
   Username: *user*
   Password: *user*
   (huruf kecil semua ya)
3. Masuk *Network* -> *WLAN* -> *SSID Settings*
   -> Pilih *SSID1* (wifi rumah Kak)
   -> ⚠️ *JANGAN ubah yang ada tulisan ARA.NET / SSID2, itu buat voucheran*
   -> Ganti *SSID Name*
4. Masuk *Security* -> Pilih *SSID1* -> *WPA Passphrase* -> Ganti password baru minimal 8 huruf
5. Kalo ada 5G, lakukan hal yang sama di *SSID1 5G* -> Ganti juga nama & password 5G biar sama
6. Klik *Save / Apply*

⚠️ *Ingat ya Kak, jangan ubah yang ada ARA.NET*

Gimana Kak, berhasil?{DISCLAIMER}"""

def get_pasang_baru_guide(nama):
    return f"""Siap Kak {nama}, mau pasang wifi AraNet ya? Mantap! 📶🏠

*Biaya pasang baru: Rp 500.000*
Sudah termasuk biaya langganan 1 bulan berjalan ya Kak, jadi tinggal pakai!

*Pilihan Paketnya ada 3 Kak:*

1️⃣ *Paket Rp 170.000 / bulan*
   Rekomendasi max 3 HP/perangkat

2️⃣ *Paket Rp 200.000 / bulan* ⭐ Paling laris
   Rekomendasi max 5 HP/perangkat

3️⃣ *Paket Rp 250.000 / bulan*
   Rekomendasi max 7 HP/perangkat

Mau pilih paket yang mana Kak?

Biar dicek coverage-nya, kirim:
📍 *Alamat lengkap + Shareloc*
📸 *Foto depan rumah*

Nanti teknisi cek apakah sudah tercover area AraNet ya Kak 🙏{DISCLAIMER}"""
# ================== END LOCKED ==================

def tanya_ai(phone, pesan_customer):
    original = pesan_customer.strip()
    pc = normalize_text(pesan_customer)
    nama = NAMA_CUSTOMER.get(phone,"")
    state = CHAT_STATE.get(phone,"")

    # CUMA GARAP GANGGUAN DISINI
    if state == "awaiting_los_answer":
        if "tidak ada" in pc or pc == "tidak":
            CHAT_STATE[phone] = ""
            return f"""Oke siap Kak {nama}, kalau *tidak ada* lampu merah LOS/PON menyala berarti kabel aman ya 🙏 (ARA paham 'Tdk ada' = Tidak ada 😉)

Coba cek gini Kak:
1. Lampu PON/Internet kedip hijau atau mati?
2. Cabut adaptor modem 10 detik, colok lagi, tunggu 2 menit
3. Coba konek lagi wifinya

Internetnya masih tidak bisa konek atau lemot Kak? Biar ARA bantu lanjut cek ya 📶{DISCLAIMER}"""
        if "ada" in pc and "merah" in pc:
            CHAT_STATE[phone] = ""
            return f"Baik Kak {nama}, kalau ada lampu merah LOS menyala itu berarti kabel fiber putus / sinyal hilang Kak 🙏\n\n1. Jangan tekuk kabel kuning kecil\n2. Cabut adaptor modem 10 detik, colok lagi, tunggu 2 menit\n3. Kalau masih merah, kirim ID Pelanggan + Foto modem + Shareloc ya, teknisi cek segera.{DISCLAIMER}"

    if pc in ["ya_huawei","huawei"] and state == "awaiting_modem_type":
        CHAT_STATE[phone] = ""
        return get_huawei_guide(nama)
    if pc in ["bukan_huawei","merek lain"] and state == "awaiting_modem_type":
        CHAT_STATE[phone] = ""
        return get_non_huawei_guide(nama)

    if pc in ["paket_170","paket_200","paket_250"]:
        paket = {"paket_170":"170.000","paket_200":"200.000","paket_250":"250.000"}[pc]
        CHAT_STATE[phone] = ""
        return f"""Siap Kak {nama}, Kakak pilih *Paket Rp {paket} / bulan* ya, mantap! 🎉

Biaya pasang tetap *Rp 500.000* sudah termasuk 1 bulan ya Kak.

Lanjut kirim:
📍 *Alamat lengkap + Shareloc*
📸 *Foto depan rumah*

Biar teknisi cek coverage area AraNet ya Kak 🙏{DISCLAIMER}"""

    if "pasang wifi" in pc or "pasang baru" in pc or "mau pasang" in pc or "biaya pasang" in pc:
        CHAT_STATE[phone] = ""
        return "SHOW_PASANG_BUTTON"

    if "password" in pc or "ganti sandi" in pc:
        if "huawei" in pc and "bukan" not in pc:
            CHAT_STATE[phone] = ""
            return get_huawei_guide(nama)
        if "bukan huawei" in pc or "merek lain" in pc or "zte" in pc or "fiberhome" in pc:
            CHAT_STATE[phone] = ""
            return get_non_huawei_guide(nama)
        if state != "awaiting_modem_type":
            CHAT_STATE[phone] = "awaiting_modem_type"
            return "SHOW_MODEM_BUTTON"

    if pc == "huawei":
        return get_huawei_guide(nama)

    if pc in ["halo","hai","halo kak","menu","0"]:
        return "SHOW_MAIN_MENU"

    return None

@app.route('/webhook', methods=['GET','POST'])
def webhook():
    if request.method=='GET': return request.args.get('hub.challenge') or "ok", 200
    try:
        data=request.get_json(force=True)
        phone=text=None
        if isinstance(data, dict) and 'data' in data:
            d=data['data']
            phone=d.get('customer_phone') or d.get('from')
            txt_obj=d.get('text')
            text=txt_obj.get('body') if isinstance(txt_obj, dict) else d.get('content') or txt_obj
            if not text:
                text = d.get('button_reply',{}).get('id') or d.get('interactive',{}).get('button_reply',{}).get('id')
        if not phone or not text: return jsonify({"status":"ok"}),200
        tc=str(text).strip()
        pc_norm = normalize_text(tc)
        print(f"IN: {tc} -> {pc_norm}")

        if not is_wifi_related(tc):
            return jsonify({"status":"ignored"}),200

        nama = NAMA_CUSTOMER.get(phone,"")

        if pc_norm in ["1","cek_tagihan"]:
            kirim_pesan(phone, f"Tagihan Kak 📄\nhttps://wiku.app/member/223825251\nLogin pakai ID Pelanggan ya Kak.{DISCLAIMER}")
            return jsonify({"status":"ok"}),200
        
        # FIX GANGGUAN SAJA
        if pc_norm in ["2","gangguan"]:
            CHAT_STATE[phone] = "awaiting_los_answer"
            kirim_pesan(phone, f"Siap Kak, apakah ada lampu merah LOS/PON di modem Kak? 🔴\n\nJawab:\n1. Ada merah\n2. Tidak ada\n\nKirim ID Pelanggan + Foto modem + Shareloc ya.", [{"id":"ada_merah","title":"Ada Merah"},{"id":"tidak_ada","title":"Tidak Ada"}])
            return jsonify({"status":"ok"}),200

        # FIX TDK ADA = TIDAK ADA (BIAR TIDAK DIAM)
        if pc_norm == "tidak ada" or pc_norm == "tidak" or "tidak ada" in pc_norm:
            # Ini yang di screenshot Kak, sebelumnya DIAM, sekarang RESPON
            if CHAT_STATE.get(phone,"") == "awaiting_los_answer" or True:
                CHAT_STATE[phone] = ""
                kirim_pesan(phone, f"""Oke siap Kak {nama}, kalau *tidak ada* lampu merah LOS/PON menyala berarti kabel aman ya Kak 🙏 (ARA ngerti 'Tdk ada' = 'Tidak ada' 😉)

Coba cek gini Kak:
1. Lampu PON/Internet kedip hijau atau mati?
2. Cabut adaptor modem 10 detik, colok lagi, tunggu 2 menit
3. Coba konek lagi wifinya

Internetnya masih tidak bisa konek atau lemot Kak?{DISCLAIMER}""")
                return jsonify({"status":"ok"}),200

        if pc_norm in ["ada_merah","ada merah"]:
            CHAT_STATE[phone] = ""
            kirim_pesan(phone, f"Baik Kak {nama}, kalau ada lampu merah LOS menyala itu berarti kabel fiber putus / sinyal hilang Kak 🙏\n\n1. Jangan tekuk kabel kuning kecil\n2. Cabut adaptor modem 10 detik, colok lagi, tunggu 2 menit\n3. Kalau masih merah, kirim ID Pelanggan + Foto modem + Shareloc ya, teknisi cek segera.{DISCLAIMER}")
            return jsonify({"status":"ok"}),200

        if pc_norm in ["3","pasang_baru"]:
            text_pasang = get_pasang_baru_guide(nama)
            buttons = [{"id":"paket_170","title":"Paket 170rb"},{"id":"paket_200","title":"Paket 200rb"},{"id":"paket_250","title":"Paket 250rb"}]
            kirim_pesan(phone, text_pasang, buttons)
            return jsonify({"status":"ok"}),200

        if pc_norm in ["4","ganti_password","ganti password"]:
            CHAT_STATE[phone] = "awaiting_modem_type"
            kirim_pesan(phone, f"Siap Kak {nama}, mau ganti password wifi ya 📶\n\nBoleh tau modemnya apa Kak?", [{"id":"ya_huawei","title":"Ya, Huawei"},{"id":"bukan_huawei","title":"Bukan, Merek Lain"}])
            return jsonify({"status":"ok"}),200

        reply_code = tanya_ai(phone, tc)
        
        if reply_code == "SHOW_MAIN_MENU":
            buttons = [{"id":"cek_tagihan","title":"📄 Cek Tagihan"},{"id":"gangguan","title":"📶 Gangguan"},{"id":"pasang_baru","title":"📦 Pasang Baru"}]
            kirim_pesan(phone, f"Halo Kak {nama}! Saya ARA AI dari AraNet 🙏\n\nAda yang bisa ARA bantu hari ini? Pilih menu di bawah ya Kak:", buttons)
        elif reply_code == "SHOW_MODEM_BUTTON":
            buttons = [{"id":"ya_huawei","title":"Ya, Huawei"},{"id":"bukan_huawei","title":"Bukan, Merek Lain"}]
            kirim_pesan(phone, f"Siap Kak {nama}, mau ganti password wifi ya 📶\n\nBoleh tau modemnya apa Kak? Biar ARA jelasin sesuai modemnya ya 🙏", buttons)
        elif reply_code == "SHOW_PASANG_BUTTON":
            text_pasang = get_pasang_baru_guide(nama)
            buttons = [{"id":"paket_170","title":"Paket 170rb"},{"id":"paket_200","title":"Paket 200rb"},{"id":"paket_250","title":"Paket 250rb"}]
            kirim_pesan(phone, text_pasang, buttons)
        elif reply_code:
            kirim_pesan(phone, reply_code)

    except Exception as e: print(f"ERROR {e}")
    return jsonify({"status":"ok"}),200

@app.route('/')
def home(): return "AraNet V26 - LOCKED Password & Pasang Baru - FIX Gangguan Tdk Ada"
