from flask import Flask, request, jsonify
from groq import Groq
import requests
import os

app = Flask(__name__)
GROQ_KEY = os.environ.get("GROQ_API_KEY","").strip()
client = Groq(api_key=GROQ_KEY) if GROQ_KEY else None
API_CO_KEY = os.environ.get("API_CO_ID_KEY","").strip()

NAMA_CUSTOMER = {}
CHAT_STATE = {}

DISCLAIMER = "\n\n🤖 _ARA AI masih dalam proses belajar, jika ada yang kurang sesuai bisa langsung tanyakan ke Admin ya_ 🙏"

def normalize_text(pesan):
    p = pesan.lower().strip()
    p = p.replace("tdk ada", "tidak ada")
    p = p.replace("gak ada", "tidak ada")
    p = p.replace("ga ada", "tidak ada")
    p = p.replace("ndak ada", "tidak ada")
    p = p.replace("buka huawai", "bukan huawei")
    p = p.replace("buka huawei", "bukan huawei")
    p = p.replace("huawai", "huawei")
    p = p.replace("huwai", "huawei")
    p = p.replace("paswot", "password")
    p = p.replace("paswod", "password")
    p = p.replace("tdk", "tidak")
    p = p.replace("gak", "tidak")
    p = p.replace("ga", "tidak")
    return p

def kirim_pesan(phone, text, buttons=None):
    url="https://chat.api.co.id/api/v1/public/messages/send"
    headers={"Authorization": f"Bearer {API_CO_KEY}", "Content-Type": "application/json"}
    if buttons:
        try:
            payload = {
                "phone_number": phone,
                "channel": "whatsapp",
                "message_type": "interactive",
                "content": {
                    "type": "button",
                    "body": {"text": text},
                    "footer": {"text": "Tinggal klik atau ketik ya Kak 👇"},
                    "action": {"buttons": [{"type": "reply", "reply": {"id": b["id"], "title": b["title"][:20]}} for b in buttons]}
                }
            }
            r = requests.post(url, headers=headers, json=payload, timeout=20)
            if r.status_code in [200,201,202]:
                return True
        except Exception as e:
            print(e)
    payload = {"phone_number": phone, "channel": "whatsapp", "message_type": "text", "content": text}
    requests.post(url, headers=headers, json=payload, timeout=20)
    return True

def is_wifi_related(pesan):
    p = normalize_text(pesan)
    if p.strip() in ["ya","iya","tidak","tidak ada","bukan","merek lain","merk lain","ya huawei","bukan huawei","ya, huawei","bukan, merek lain","tidak_ada","ada_merah","ya_huawei","bukan_huawei"]:
        return True
    keywords = ["wifi","internet","lemot","los","merah","modem","router","password","huawei","zte","fiberhome","paket","pasang","gangguan","lampu","aranet","tagihan","wiku","halo","hai"]
    return any(k in p for k in keywords)

# ============ LOCKED - JANGAN DIUBAH ============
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
    return "AraNet V29 - Fix Ya/Bukan/Tdk/Merek Lain"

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
        print(f"IN: {tc} -> {pc_norm} STATE: {CHAT_STATE.get(phone)}")

        if not is_wifi_related(tc):
            return jsonify({"status":"ignored"}),200

        nama = NAMA_CUSTOMER.get(phone,"")
        state = CHAT_STATE.get(phone,"")

        # ===== FIX GANGGUAN TDK ADA BIAR TIDAK DIAM =====
        if state == "awaiting_los_answer":
            if "tidak ada" in pc_norm:
                CHAT_STATE[phone] = ""
                kirim_pesan(phone, f"""Oke siap Kak {nama}, kalau *tidak ada* lampu merah LOS/PON berarti kabel aman ya 🙏 (ARA paham 'Tdk ada' = Tidak ada 😉)

Coba gini Kak:
1. Cabut adaptor modem 10 detik, colok lagi, tunggu 2 menit
2. Cek lampu PON/Internet kedip hijau?

Internetnya masih tidak konek atau lemot Kak?"""+DISCLAIMER)
                return jsonify({"status":"ok"}),200
            if "ada" in pc_norm and "merah" in pc_norm:
                CHAT_STATE[phone] = ""
                kirim_pesan(phone, f"Baik Kak {nama}, kalau ada lampu merah LOS menyala itu berarti kabel fiber putus / sinyal hilang Kak 🙏\n\n1. Jangan tekuk kabel kuning kecil\n2. Cabut adaptor modem 10 detik, colok lagi, tunggu 2 menit\n3. Kalau masih merah, kirim ID Pelanggan + Foto modem + Shareloc ya, teknisi cek segera."+DISCLAIMER)
                return jsonify({"status":"ok"}),200

        # ===== PILIHAN JENIS MODEM - SESUAI PERMINTAAN KAKAK =====
        # Jawab: ya jika huawai, atau bukan, tdk, tidak, merek lain jika bukan huawai
        if state == "awaiting_modem_type":
            # YA = HUAWEI
            if pc_norm in ["ya","iya","ya huawei","iya huawei","huawei","ya_huawei"]:
                CHAT_STATE[phone] = ""
                kirim_pesan(phone, get_huawei_guide(nama))
                return jsonify({"status":"ok"}),200
            # BUKAN / TDK / TIDAK / MEREK LAIN = BUKAN HUAWEI
            if pc_norm in ["bukan","tidak","tidak ada","bukan huawei","bukan_huawei","merek lain","merk lain","merek lain jika bukan huawai","selain huawei","zte","fiberhome"]:
                CHAT_STATE[phone] = ""
                note = ""
                if "buka" in tc.lower():
                    note = f'(Oke Kak, "{tc}" maksudnya *bukan Huawei* ya 😉)\n\n'
                kirim_pesan(phone, get_non_huawei_guide(nama, note))
                return jsonify({"status":"ok"}),200

        # Jika tdk ada tanpa state (screenshot Tdk ada)
        if "tidak ada" in pc_norm and len(pc_norm) < 20:
            CHAT_STATE[phone] = ""
            kirim_pesan(phone, f"""Oke siap Kak {nama}, kalau *tidak ada* lampu merah berarti kabel aman ya Kak 🙏 (ARA ngerti 'Tdk ada' = 'Tidak ada' 😉)

Coba cabut adaptor modem 10 detik, colok lagi, tunggu 2 menit, coba konek lagi.

Masih lemot atau tidak konek Kak?"""+DISCLAIMER)
            return jsonify({"status":"ok"}),200

        # Trigger ganti password - KASIH PILIHAN YA/BUKAN/TDK/MEREK LAIN
        if "ganti password" in pc_norm or "ganti sandi" in pc_norm or "password wifi" in pc_norm or pc_norm == "cara ganti password":
            if "huawei" in pc_norm and "bukan" not in pc_norm:
                CHAT_STATE[phone] = ""
                kirim_pesan(phone, get_huawei_guide(nama))
                return jsonify({"status":"ok"}),200
            if "bukan huawei" in pc_norm or "merek lain" in pc_norm:
                CHAT_STATE[phone] = ""
                kirim_pesan(phone, get_non_huawei_guide(nama))
                return jsonify({"status":"ok"}),200
            
            # INI YANG KAKAK MAU - PILIHAN JENIS MODEM
            CHAT_STATE[phone] = "awaiting_modem_type"
            text_tanya = f"""Siap Kak {nama}, mau ganti password wifi ya 📶

Boleh tau modemnya apa Kak? Biar ARA jelasin sesuai modemnya ya 🙏

Tinggal jawab:
• *Ya* jika Huawei (Huawai)
• *Bukan / Tdk / Tidak / Merek lain* jika bukan Huawei"""

            kirim_pesan(phone, text_tanya, [{"id":"ya_huawei","title":"Ya, Huawei"},{"id":"bukan_huawei","title":"Bukan, Merek Lain"}])
            return jsonify({"status":"ok"}),200

        if "pasang" in pc_norm and "wifi" in pc_norm:
            kirim_pesan(phone, get_pasang_baru_guide(nama), [{"id":"paket_170","title":"Paket 170rb"},{"id":"paket_200","title":"Paket 200rb"},{"id":"paket_250","title":"Paket 250rb"}])
            return jsonify({"status":"ok"}),200

        if "tagihan" in pc_norm or "wiku" in pc_norm:
            kirim_pesan(phone, f"Tagihan Kak 📄\nhttps://wiku.app/member/223825251\nLogin pakai ID Pelanggan ya Kak."+DISCLAIMER)
            return jsonify({"status":"ok"}),200

        if "gangguan" in pc_norm or "los" in pc_norm:
            CHAT_STATE[phone] = "awaiting_los_answer"
            kirim_pesan(phone, f"Siap Kak, apakah ada lampu merah LOS/PON di modem Kak? 🔴\n\nTinggal jawab *Ya, ada merah* atau *Tidak ada* ya Kak 🙏", [{"id":"ada_merah","title":"Ya, Ada Merah"},{"id":"tidak_ada","title":"Tidak Ada"}])
            return jsonify({"status":"ok"}),200

        if pc_norm in ["halo","hai","halo kak"]:
            kirim_pesan(phone, f"Halo Kak {nama}! Saya ARA AI dari AraNet 🙏\n\nAda yang bisa ARA bantu hari ini? Ketik *ganti password*, *gangguan*, atau *pasang baru* ya Kak 🙏")
            return jsonify({"status":"ok"}),200

    except Exception as e:
        print(f"ERROR {e}")
    return jsonify({"status":"ok"}),200
