from flask import Flask, request, jsonify
from groq import Groq
import requests
import os
import re
import json
from datetime import datetime
from difflib import get_close_matches

app = Flask(__name__)
GROQ_KEY = os.environ.get("GROQ_API_KEY","").strip()
client = Groq(api_key=GROQ_KEY) if GROQ_KEY else None
API_CO_KEY = os.environ.get("API_CO_ID_KEY","").strip()

CHAT_MEMORY = {}
NAMA_CUSTOMER = {}
CHAT_STATE = {}
LEARN_FILE = "wifi_learning.json"

WIFI_KEYWORDS = ["wifi","internet","lemot","lambat","los","merah","modem","router","sinyal","jaringan","password","sandi","ssid","huawei","zte","fiberhome","5g","paket","promo","harga","pasang","daftar","gangguan","putus","lampu","coverage","alamat","teknisi","aranet","id pelanggan","bukan","merek","lain","ya","tidak","buka","pendaftaran","biaya"]
BILLING_KEYWORDS = ["tagihan","bayar","wiku","bill","lunas"]
ARANET_KEYWORDS = ["tagihan","wiku","aranet","pasang baru","pasang wifi","pasang","coverage","tercover","id pelanggan","teknisi","promo aranet","harga paket","bayar","pendaftaran"]

DISCLAIMER = "\n\n🤖 _ARA AI masih dalam proses belajar, jika ada yang kurang sesuai bisa langsung tanyakan ke Admin ya_ 🙏"

# ================= FUNGSI KIRIM PESAN + TOMBOL =================
def kirim_pesan(phone, text, buttons=None):
    url="https://chat.api.co.id/api/v1/public/messages/send"
    headers={"Authorization": f"Bearer {API_CO_KEY}", "Content-Type": "application/json"}
    
    # Coba kirim dengan tombol (format API.co.id interactive)
    if buttons:
        try:
            # Format 1: interactive buttons (umum dipakai API.co.id / WATI / Meta)
            payload_interactive = {
                "phone_number": phone,
                "channel": "whatsapp",
                "message_type": "interactive",
                "content": {
                    "type": "button",
                    "body": {"text": text},
                    "footer": {"text": "Pilih salah satu 👇"},
                    "action": {
                        "buttons": [
                            {"type": "reply", "reply": {"id": b["id"], "title": b["title"][:20]}} for b in buttons
                        ]
                    }
                }
            }
            r = requests.post(url, headers=headers, json=payload_interactive, timeout=20)
            print(f"KIRIM BUTTON status {r.status_code}: {r.text[:200]}")
            if r.status_code in [200,201,202]:
                return True
        except Exception as e:
            print(f"Button send failed: {e}")

        # Fallback jika interactive tidak didukung, kirim text dengan pilihan angka
        # Biar tetap bisa diklik (user balas angka)
        text_with_buttons = text + "\n\n"
        for i, b in enumerate(buttons, 1):
            text_with_buttons += f"{i}. {b['title']}\n"
        text_with_buttons += "\nBalas angka atau klik tombol di atas ya Kak 🙏"
        payload = {"phone_number": phone, "channel": "whatsapp", "message_type": "text", "content": text_with_buttons}
        requests.post(url, headers=headers, json=payload, timeout=20)
        return True
    else:
        payload = {"phone_number": phone, "channel": "whatsapp", "message_type": "text", "content": text}
        requests.post(url, headers=headers, json=payload, timeout=20)
        return True

def is_huawei_fuzzy(pesan):
    p = pesan.lower()
    if re.search(r"(bukan|buka)\s+hu?a?wa?i?", p): return False
    if any(x in p for x in ["huawei","huawai","huwai","hauwei","huwawai"]): return True
    return False

def is_non_huawei_fuzzy(pesan):
    p = pesan.lower()
    if re.search(r"(bukan|buka)\s+hu?a?w?a?i?", p): return True
    if "merek lain" in p or "merk lain" in p or "selain huawei" in p: return True
    if "zte" in p or "fiberhome" in p: return True
    if p.strip() in ["bukan","tidak","tdk","buka","merek lain","merk lain","lain","bukan huawei","buka huawai"]: return True
    return False

def is_pasang_baru(pesan):
    p = pesan.lower()
    return any(k in p for k in ["pasang wifi","pasang baru","mau pasang","ingin pasang","daftar wifi","pendaftaran","biaya pasang","berapa biaya"])

def is_wifi_related(pesan):
    p=pesan.lower()
    if p.strip() in ["1","2","3","ya_huawei","bukan_huawei","paket_170","paket_200","paket_250","cek_tagihan","gangguan","pasang_baru","ganti_password"]: return True
    if is_pasang_baru(p): return True
    if is_huawei_fuzzy(p) or is_non_huawei_fuzzy(p): return True
    return any(kw in p for kw in WIFI_KEYWORDS)

def cari_nama(pesan):
    m=re.search(r"nama sy ([a-z]{3,15})", pesan.lower())
    return m.group(1).title() if m else None

def get_huawei_guide(nama, typo_note=""):
    return f"""{typo_note}Oke siap Kak {nama}, modemnya *Huawei* ya 📶

1. Buka browser ketik *192.168.100.1*
2. Login:
   Username: *root*
   Password: *root1234*
3. Pilih menu *Advanced* -> *WLAN* -> *2.4G Basic Network*
   -> Pilih *SSID Index 1* (wifi rumah) ⚠️ JANGAN pilih ARA.NET / Index 2
4. *Advanced -> WLAN -> 2.4G Advanced Network* -> Index 1 -> *WPA PreSharedKey* -> Ganti password min 8 huruf
5. Jika ada 5G, sama di *Advanced -> WLAN -> 5G Basic & 5G Advanced Network* -> Index 1
6. Klik *Apply*

⚠️ Jangan ubah yang ada ARA.NET ya Kak!{DISCLAIMER}"""

def get_non_huawei_guide(nama, typo_note=""):
    return f"""{typo_note}Oke siap Kak {nama}, modemnya *selain Huawei* ya 📶

1. Buka browser ketik *192.168.1.1*
2. Login: *user* / *user*
3. *Network* -> *WLAN* -> *SSID Settings* -> Pilih *SSID1* (wifi rumah) ⚠️ JANGAN pilih ARA.NET
4. *Security* -> *SSID1* -> *WPA Passphrase* -> Ganti password min 8 huruf
5. Jika ada 5G, sama di *SSID1 5G*
6. Klik *Save / Apply*

⚠️ Jangan ubah yang ada ARA.NET!{DISCLAIMER}"""

def get_pasang_baru_guide(nama):
    return f"""Siap Kak {nama}, mau pasang wifi AraNet ya? Mantap! 📶🏠

*Biaya pasang baru: Rp 500.000*
Sudah termasuk biaya langganan 1 bulan berjalan ya Kak!

*Pilihan Paketnya ada 3 Kak:*

1️⃣ *Paket Rp 170.000 / bulan*
   Rekomendasi max 3 HP/perangkat

2️⃣ *Paket Rp 200.000 / bulan* ⭐ Paling laris
   Rekomendasi max 5 HP/perangkat

3️⃣ *Paket Rp 250.000 / bulan*
   Rekomendasi max 7 HP/perangkat

Biar dicek coverage-nya, kirim:
📍 *Alamat lengkap + Shareloc*
📸 *Foto depan rumah*{DISCLAIMER}"""

def tanya_ai(phone, pesan_customer):
    nb=cari_nama(pesan_customer)
    if nb: NAMA_CUSTOMER[phone]=nb
    nama=NAMA_CUSTOMER.get(phone,"")
    pc=pesan_customer.lower()
    original_text = pesan_customer.strip()
    state = CHAT_STATE.get(phone,"")

    # Handle klik tombol (ID dari button)
    if pc in ["ya_huawei","huawei","1"] and state == "awaiting_modem_type":
        CHAT_STATE[phone] = ""
        return get_huawei_guide(nama)
    if pc in ["bukan_huawei","merek lain","2"] and state == "awaiting_modem_type":
        CHAT_STATE[phone] = ""
        return get_non_huawei_guide(nama, f'(Oke Kak, "{original_text}" berarti *selain Huawei* ya 😉)\n\n' if "buka" in pc else "")

    if pc in ["paket_170","paket_200","paket_250"]:
        paket = {"paket_170":"170.000","paket_200":"200.000","paket_250":"250.000"}[pc]
        CHAT_STATE[phone] = ""
        return f"""Siap Kak {nama}, Kakak pilih *Paket Rp {paket} / bulan* ya, mantap! 🎉

Biaya pasang tetap *Rp 500.000* sudah termasuk 1 bulan ya Kak.

Lanjut kirim:
📍 *Alamat lengkap + Shareloc*
📸 *Foto depan rumah*

Biar teknisi cek coverage area AraNet ya Kak 🙏{DISCLAIMER}"""

    if is_pasang_baru(pc):
        CHAT_STATE[phone] = ""
        # Akan dikirim dengan tombol pilih paket
        return "SHOW_PASANG_BUTTON"

    if state == "awaiting_modem_type":
        if is_non_huawei_fuzzy(pc): 
            CHAT_STATE[phone] = ""
            return get_non_huawei_guide(nama)
        if is_huawei_fuzzy(pc):
            CHAT_STATE[phone] = ""
            return get_huawei_guide(nama)

    if is_non_huawei_fuzzy(pc) and any(k in pc for k in ["paswot","password","caranya"]):
        CHAT_STATE[phone] = ""
        return get_non_huawei_guide(nama, f'(Oke Kak, "{original_text}" maksudnya *bukan Huawei* ya 😉)\n\n')

    if "paswot" in pc or "password" in pc or "ganti sandi" in pc or "ganti nama wifi" in pc:
        if is_huawei_fuzzy(pc):
            CHAT_STATE[phone] = ""
            return get_huawei_guide(nama)
        if is_non_huawei_fuzzy(pc):
            CHAT_STATE[phone] = ""
            return get_non_huawei_guide(nama)
        CHAT_STATE[phone] = "awaiting_modem_type"
        return "SHOW_MODEM_BUTTON"

    if is_huawei_fuzzy(pc) and len(pc) < 20:
        CHAT_STATE[phone] = ""
        return get_huawei_guide(nama)

    # Untuk gangguan & halo, kasih menu
    if pc in ["halo","hai","hi","halo kak","halo min","menu","0"]:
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
            # Jika dari button, biasanya ada di interactive / button_reply
            if not text:
                text = d.get('button_reply',{}).get('id') or d.get('interactive',{}).get('button_reply',{}).get('id') or d.get('list_reply',{}).get('id')
        if not phone or not text: return jsonify({"status":"ok"}),200
        tc=str(text).strip()
        print(f"IN dari {phone}: {tc}")

        if not is_wifi_related(tc) and tc.lower() not in ["halo","hai","menu","1","2","3","4","ya_huawei","bukan_huawei","paket_170","paket_200","paket_250"]:
            return jsonify({"status":"ignored"}),200

        tc_low = tc.lower()
        nama = NAMA_CUSTOMER.get(phone,"")

        # === HANDLE TOMBOL UTAMA ===
        if tc_low in ["1","cek_tagihan"]:
            kirim_pesan(phone, f"Tagihan Kak 📄\nhttps://wiku.app/member/223825251\nLogin pakai ID Pelanggan ya Kak.{DISCLAIMER}")
            return jsonify({"status":"ok"}),200
        if tc_low in ["2","gangguan"]:
            kirim_pesan(phone, f"Siap Kak, apakah ada lampu merah LOS/PON di modem Kak? 🔴\nKirim ID Pelanggan + Foto modem + Shareloc ya.{DISCLAIMER}")
            return jsonify({"status":"ok"}),200
        if tc_low in ["3","pasang_baru","paket_170","paket_200","paket_250"]:
            if tc_low == "pasang_baru" or tc_low == "3":
                text_pasang = get_pasang_baru_guide(nama)
                buttons = [
                    {"id":"paket_170","title":"Paket 170rb"},
                    {"id":"paket_200","title":"Paket 200rb"},
                    {"id":"paket_250","title":"Paket 250rb"}
                ]
                kirim_pesan(phone, text_pasang, buttons)
            else:
                reply = tanya_ai(phone, tc)
                kirim_pesan(phone, reply)
            return jsonify({"status":"ok"}),200
        if tc_low in ["4","ganti_password"]:
            CHAT_STATE[phone] = "awaiting_modem_type"
            kirim_pesan(phone, f"Siap Kak {nama}, mau ganti password wifi ya 📶\n\nBoleh tau modemnya apa Kak?", 
                        [{"id":"ya_huawei","title":"Ya, Huawei"},{"id":"bukan_huawei","title":"Bukan, Merek Lain"}])
            return jsonify({"status":"ok"}),200

        reply_code = tanya_ai(phone, tc)
        
        if reply_code == "SHOW_MAIN_MENU":
            buttons = [
                {"id":"cek_tagihan","title":"📄 Cek Tagihan"},
                {"id":"gangguan","title":"📶 Gangguan"},
                {"id":"pasang_baru","title":"📦 Pasang Baru"}
            ]
            kirim_pesan(phone, f"Halo Kak {nama}! Saya ARA AI dari AraNet 🙏\n\nAda yang bisa ARA bantu hari ini? Pilih menu di bawah ya Kak:", buttons)
        
        elif reply_code == "SHOW_MODEM_BUTTON":
            buttons = [
                {"id":"ya_huawei","title":"Ya, Huawei"},
                {"id":"bukan_huawei","title":"Bukan, Merek Lain"}
            ]
            kirim_pesan(phone, f"Siap Kak {nama}, mau ganti password wifi ya 📶\n\nBoleh tau modemnya apa Kak? Biar ARA jelasin sesuai modemnya ya 🙏", buttons)
        
        elif reply_code == "SHOW_PASANG_BUTTON":
            text_pasang = get_pasang_baru_guide(nama)
            buttons = [
                {"id":"paket_170","title":"Paket 170rb"},
                {"id":"paket_200","title":"Paket 200rb"},
                {"id":"paket_250","title":"Paket 250rb"}
            ]
            kirim_pesan(phone, text_pasang, buttons)
        
        elif reply_code:
            kirim_pesan(phone, reply_code)
        else:
            # Fallback AI Groq jika bukan case tombol
            if client and is_wifi_related(tc):
                try:
                    comp=client.chat.completions.create(model="openai/gpt-oss-20b", messages=[{"role":"user","content":tc}], temperature=0.3, max_tokens=300)
                    ans=comp.choices[0].message.content + DISCLAIMER
                    kirim_pesan(phone, ans)
                except:
                    kirim_pesan(phone, f"Baik Kak {nama}, bisa kirim ID Pelanggan + foto modemnya Kak?{DISCLAIMER}")

    except Exception as e: print(f"ERROR {e}")
    return jsonify({"status":"ok"}),200

@app.route('/')
def home(): return "AraNet V24 - Tombol Cepat Aktif"
