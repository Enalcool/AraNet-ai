from flask import Flask, request, jsonify
from groq import Groq
import requests
import os
import re
import json

app = Flask(__name__)
GROQ_KEY = os.environ.get("GROQ_API_KEY","").strip()
client = Groq(api_key=GROQ_KEY) if GROQ_KEY else None
API_CO_KEY = os.environ.get("API_CO_ID_KEY","").strip()

NAMA_CUSTOMER = {}
CHAT_STATE = {}

DISCLAIMER = "\n\n🤖 _ARA AI masih dalam proses belajar, jika ada yang kurang sesuai bisa langsung tanyakan ke Admin ya_ 🙏"

# ============ KAMUS SINGKATAN ============
def normalize_text(pesan):
    p = pesan.lower().strip()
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
    p = p.replace("huwawai", "huawei")
    p = p.replace("paswot", "password")
    p = p.replace("paswod", "password")
    p = p.replace("pasword", "password")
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
                    "footer": {"text": "Pilih jawaban 👇"},
                    "action": {"buttons": [{"type": "reply", "reply": {"id": b["id"], "title": b["title"][:20]}} for b in buttons]}
                }
            }
            r = requests.post(url, headers=headers, json=payload_interactive, timeout=20)
            if r.status_code in [200,201,202]:
                return True
        except Exception as e:
            print(f"Button error {e}")
    payload = {"phone_number": phone, "channel": "whatsapp", "message_type": "text", "content": text}
    requests.post(url, headers=headers, json=payload, timeout=20)
    return True

def is_wifi_related(pesan):
    p = normalize_text(pesan)
    if "tidak ada" in p or p.strip() in ["tidak","ya","iya","bukan","ada","halo","hai","gangguan","pasang baru","ganti password","tagihan","ya huawei","bukan huawei","ya, huawei","bukan, merek lain","tidak_ada","ada_merah","paket_170","paket_200","paket_250"]:
        return True
    keywords = ["wifi","internet","lemot","lambat","los","pon","merah","modem","router","sinyal","jaringan","password","ssid","huawei","zte","fiberhome","paket","harga","pasang","gangguan","putus","lampu","coverage","alamat","teknisi","aranet","id pelanggan","wiku","tagihan","bayar"]
    return any(kw in p for kw in keywords)

# ============ LOCKED - JANGAN DIUBAH - VERSI BAGUS ============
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
# ============ END LOCKED ============

@app.route('/')
def home():
    return "AraNet V28 - No Angka - Fix Deploy OK"

@app.route('/webhook', methods=['GET','POST'])
def webhook():
    if request.method=='GET':
        return request.args.get('hub.challenge') or "ok", 200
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
        if not phone or not text:
            return jsonify({"status":"ok"}),200
        
        tc=str(text).strip()
        pc_norm = normalize_text(tc)
        print(f"IN: {tc} -> NORM: {pc_norm} | STATE: {CHAT_STATE.get(phone)}")

        if not is_wifi_related(tc):
            if pc_norm in ["ya","tidak","tidak ada","ya huawei","bukan huawei","bukan","ada","tidak_ada","ada_merah"]:
                pass
            else:
                return jsonify({"status":"ignored"}),200

        nama = NAMA_CUSTOMER.get(phone,"")
        state = CHAT_STATE.get(phone,"")

        # STATE GANGGUAN - TANPA ANGKA
        if state == "awaiting_los_answer":
            if "tidak ada" in pc_norm or pc_norm in ["tidak","tidak_ada"]:
                CHAT_STATE[phone] = ""
                kirim_pesan(phone, f"""Oke siap Kak {nama}, kalau *tidak ada* lampu merah LOS/PON berarti kabel aman ya 🙏 (ARA paham 'Tdk ada' = Tidak ada 😉)

Coba gini Kak:
1. Cabut adaptor modem 10 detik, colok lagi, tunggu 2 menit
2. Cek lampu PON/Internet kedip hijau?

Internetnya masih tidak konek atau lemot Kak?"""+DISCLAIMER)
                return jsonify({"status":"ok"}),200
            if "ada" in pc_norm and "merah" in pc_norm or pc_norm in ["ya","iya","ada","ada_merah","iya ada"]:
                if "huawei" not in pc_norm:
                    CHAT_STATE[phone] = ""
                    kirim_pesan(phone, f"Baik Kak {nama}, kalau ada lampu merah LOS menyala itu berarti kabel fiber putus / sinyal hilang Kak 🙏\n\n1. Jangan tekuk kabel kuning kecil\n2. Cabut adaptor modem 10 detik, colok lagi, tunggu 2 menit\n3. Kalau masih merah, kirim ID Pelanggan + Foto modem + Shareloc ya, teknisi cek segera."+DISCLAIMER)
                    return jsonify({"status":"ok"}),200

        # STATE PASSWORD - TANPA ANGKA
        if state == "awaiting_modem_type":
            if pc_norm in ["ya","iya","ya huawei","iya huawei","huawei","ya_huawei"]:
                CHAT_STATE[phone] = ""
                kirim_pesan(phone, get_huawei_guide(nama))
                return jsonify({"status":"ok"}),200
            if pc_norm in ["bukan","bukan huawei","bukan_huawei","merek lain","merk lain","tidak huawei"]:
                CHAT_STATE[phone] = ""
                kirim_pesan(phone, get_non_huawei_guide(nama))
                return jsonify({"status":"ok"}),200

        # MENU TANPA ANGKA
        if "tidak ada" in pc_norm and state == "":
            CHAT_STATE[phone] = ""
            kirim_pesan(phone, f"""Oke siap Kak {nama}, kalau *tidak ada* lampu merah berarti kabel aman ya Kak 🙏 (ARA ngerti 'Tdk ada' = 'Tidak ada' 😉)

Coba:
1. Cabut adaptor modem 10 detik, colok lagi
2. Tunggu 2 menit
3. Coba konek lagi

Masih tidak bisa konek atau lemot Kak?"""+DISCLAIMER)
            return jsonify({"status":"ok"}),200

        if "gangguan" in pc_norm or "los" in pc_norm or "pon" in pc_norm or "internet mati" in pc_norm:
            CHAT_STATE[phone] = "awaiting_los_answer"
            kirim_pesan(phone, f"Siap Kak, apakah ada lampu merah LOS/PON di modem Kak? 🔴\n\nKirim ID Pelanggan + Foto modem + Shareloc ya.", [{"id":"ada_merah","title":"Ya, Ada Merah"},{"id":"tidak_ada","title":"Tidak Ada"}])
            return jsonify({"status":"ok"}),200

        if "pasang" in pc_norm and ("wifi" in pc_norm or "baru" in pc_norm or "daftar" in pc_norm):
            kirim_pesan(phone, get_pasang_baru_guide(nama), [{"id":"paket_170","title":"Paket 170rb"},{"id":"paket_200","title":"Paket 200rb"},{"id":"paket_250","title":"Paket 250rb"}])
            return jsonify({"status":"ok"}),200

        if "ganti password" in pc_norm or "ganti sandi" in pc_norm or "cara ganti" in pc_norm or "password wifi" in pc_norm:
            if "huawei" in pc_norm and "bukan" not in pc_norm:
                CHAT_STATE[phone] = ""
                kirim_pesan(phone, get_huawei_guide(nama))
                return jsonify({"status":"ok"}),200
            if "bukan huawei" in pc_norm:
                CHAT_STATE[phone] = ""
                kirim_pesan(phone, get_non_huawei_guide(nama))
                return jsonify({"status":"ok"}),200
            CHAT_STATE[phone] = "awaiting_modem_type"
            kirim_pesan(phone, f"Siap Kak {nama}, mau ganti password wifi ya 📶\n\nBoleh tau modemnya apa Kak? Biar ARA jelasin sesuai modemnya ya 🙏", [{"id":"ya_huawei","title":"Ya, Huawei"},{"id":"bukan_huawei","title":"Bukan, Merek Lain"}])
            return jsonify({"status":"ok"}),200

        if "tagihan" in pc_norm or "wiku" in pc_norm or "bayar" in pc_norm:
            kirim_pesan(phone, f"Tagihan Kak 📄\nhttps://wiku.app/member/223825251\nLogin pakai ID Pelanggan ya Kak."+DISCLAIMER)
            return jsonify({"status":"ok"}),200

        if pc_norm in ["halo","hai","halo kak","menu","0"]:
            kirim_pesan(phone, f"Halo Kak {nama}! Saya ARA AI dari AraNet 🙏\n\nAda yang bisa ARA bantu hari ini?\n\nKetik: *gangguan*, *ganti password*, atau *pasang baru* ya Kak 🙏", [{"id":"gangguan","title":"📶 Gangguan"},{"id":"ganti_password","title":"🔑 Ganti Password"},{"id":"pasang_baru","title":"📦 Pasang Baru"}])
            return jsonify({"status":"ok"}),200

    except Exception as e:
        print(f"ERROR {e}")
    return jsonify({"status":"ok"}),200
