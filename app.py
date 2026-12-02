from flask import Flask, request, jsonify
from groq import Groq
import requests
import os
import re
import json
from datetime import datetime
from urllib.parse import quote

app = Flask(__name__)
GROQ_KEY = os.environ.get("GROQ_API_KEY","").strip()
client = Groq(api_key=GROQ_KEY) if GROQ_KEY else None
API_CO_KEY = os.environ.get("API_CO_ID_KEY","").strip()

CHAT_MEMORY = {}
NAMA_CUSTOMER = {}

LEARN_FILE = "wifi_learning.json"

WIFI_KEYWORDS = [
    "wifi","internet","lemot","lambat","lelet","buffering","lag","ping",
    "los","pon","merah","modem","router","sinyal","jaringan","konek","koneksi","tersambung",
    "password","sandi","ssid","nama wifi","paswot","paswod","pasword","huawei","5v5","hg8245","zte","fiberhome",
    "paket","mbps","kecepatan","promo","harga","pasang","daftar","langganan",
    "gangguan","putus","mati","tidak ada internet","hilang","rusak","error","lampu",
    "pindah","coverage","area","alamat","foto rumah","shareloc","teknisi","aranet","id pelanggan"
]
BILLING_KEYWORDS = ["tagihan","bayar","wiku","bill","lunas","jatuh tempo","pembayaran"]
ARANET_KEYWORDS = ["tagihan","wiku","aranet","pasang baru","coverage","tercover","id pelanggan","teknisi","promo aranet","harga paket","bayar"]

DISCLAIMER = "\n\n🤖 _ARA AI masih dalam proses belajar, jika ada yang kurang sesuai bisa langsung tanyakan ke Admin ya_ 🙏"

def cari_di_internet(query):
    try:
        url = f"https://api.duckduckgo.com/?q={quote(query)}&format=json&no_html=1&skip_disambig=1"
        res = requests.get(url, timeout=8)
        data = res.json()
        hasil = ""
        if data.get("AbstractText"): hasil += data["AbstractText"] + "\n"
        return hasil.strip()[:1000] if hasil.strip() else None
    except: return None

def perlu_cari_internet(pesan):
    p=pesan.lower()
    if any(k in p for k in ARANET_KEYWORDS): return False
    if any(k in p for k in ["apa itu","kenapa","bagaimana cara","cara","pengertian","fungsi","apa bedanya"]): return True
    if "huawei" in p or "5v5" in p or "router" in p: return True
    return False

def load_learning():
    try:
        if os.path.exists(LEARN_FILE):
            with open(LEARN_FILE, "r", encoding="utf-8") as f: return json.load(f)
    except: pass
    return []

def save_learning(pesan, kategori):
    try:
        data=load_learning()
        if any(d["pesan"].lower() == pesan.lower() for d in data[-50:]): return
        data.append({"tanggal": datetime.now().strftime("%Y-%m-%d %H:%M"), "pesan": pesan, "kategori": kategori})
        data=data[-200:]
        with open(LEARN_FILE, "w", encoding="utf-8") as f: json.dump(data, f, ensure_ascii=False, indent=2)
    except: pass

def get_kategori(pesan):
    p=pesan.lower()
    if any(k in p for k in BILLING_KEYWORDS): return "TAGIHAN"
    if "paswot" in p or "password" in p: return "GANTI_PASSWORD"
    if "los" in p or "merah" in p or "lampu" in p: return "LOS_MERAH"
    if "lemot" in p or "gangguan" in p or "koneksi" in p: return "GANGGUAN_LEMOT"
    return "WIFI_UMUM"

def is_wifi_related(pesan):
    p=pesan.lower()
    if p.strip() in ["halo","hai","hi","halo kak","menu","1","2","3","4","tdk ada","tidak ada","ada","sudah","belum","oke","ok","ya","tidak","ga ada","merah","pagi","siang","belum","huawei","bukan huawei","zte","fiberhome"]: return True
    return any(kw in p for kw in WIFI_KEYWORDS + BILLING_KEYWORDS)

def is_billing_question(pesan): return any(k in pesan.lower() for k in BILLING_KEYWORDS)
def cari_nama(pesan):
    m=re.search(r"nama sy ([a-z]{3,15})", pesan.lower())
    return m.group(1).title() if m else None

def tanya_ai(phone, pesan_customer):
    if not client: return None
    nb=cari_nama(pesan_customer)
    if nb: NAMA_CUSTOMER[phone]=nb
    nama=NAMA_CUSTOMER.get(phone,"")
    riwayat=CHAT_MEMORY.get(phone,[])
    pc=pesan_customer.lower()

    if is_wifi_related(pesan_customer) and len(pesan_customer) > 5:
        save_learning(pesan_customer, get_kategori(pesan_customer))

    # === FIX LAMPU MERAH ===
    if "lampu merah" in pc or "los merah" in pc or "pon merah" in pc or ("merah" in pc and ("menyala" in pc or "lampu" in pc or "modem" in pc or "koneksi" in pc)):
        return f"Baik Kak {nama}, kalau Wifi tidak ada koneksi & ada lampu merah LOS menyala itu berarti kabel fiber putus / sinyal hilang Kak 🙏\n\n1. Jangan tekuk kabel kuning kecil\n2. Cabut adaptor modem 10 detik, colok lagi, tunggu 2 menit\n3. Kalau masih merah, kirim ID Pelanggan + Foto modem + Shareloc ya, teknisi cek segera.{DISCLAIMER}"

    if "tdk ada" in pc or "tidak ada" in pc or pc.strip() in ["tidak","tdk","ga ada","gak ada"]:
        if len(pc) < 20:
            return f"Oke Kak {nama} 👍\nCoba cabut adaptor modem 10 detik lalu colok lagi ya, tunggu 2 menit sampai lampu hijau semua.\nSudah normal kembali Kak?{DISCLAIMER}"

    # === LOGIKA BARU: GANTI PASSWORD - TANYA JENIS MODEM ===
    if "paswot" in pc or "password" in pc or "pasword" in pc or "ganti sandi" in pc or "ganti nama wifi" in pc:
        # Jika sudah sebut huawei
        if "huawei" in pc or "5v5" in pc or "hg8245" in pc:
            return f"""Baik Kak {nama}, karena modemnya *Huawei* begini caranya Kak 📶

*Cara Ganti Password Huawei:*
1. Buka browser ketik *192.168.100.1*
2. Username: *root* (huruf kecil semua)
   Password: *root1234* (huruf kecil semua)
3. Masuk menu *WLAN* -> *WLAN Basic Configuration* -> Ganti *SSID Name* (nama wifi)
4. Masuk *WLAN Advanced Configuration* -> *WPA PreSharedKey* -> Ganti password baru minimal 8 huruf
5. Klik *Apply*, modem akan restart otomatis

Kalau lupa password lama, kirim ID Pelanggan ya Kak, biar di reset dari pusat.{DISCLAIMER}"""

        # Jika sudah sebut bukan huawei / zte / fiberhome
        if "bukan huawei" in pc or "zte" in pc or "fiberhome" in pc or "selain huawei" in pc or "biasa" in pc:
            return f"""Baik Kak {nama}, karena modemnya *selain Huawei* begini caranya Kak 📶

*Cara Ganti Password Modem Biasa:*
1. Buka browser ketik *192.168.1.1*
2. Username: *user* (huruf kecil semua)
   Password: *user* (huruf kecil semua)
3. Masuk menu *Network* -> *WLAN* -> *SSID Settings* -> Ganti nama wifi
4. Masuk *Security* -> *WPA Passphrase* -> Ganti password baru minimal 8 huruf
5. Klik *Save/Apply*, modem akan restart otomatis

Kalau tidak bisa login, kirim ID Pelanggan ya Kak.{DISCLAIMER}"""

        # Jika belum jelas modemnya apa -> TANYA DULU
        return f"""Siap Kak {nama}, mau ganti password wifi ya 📶

Boleh tau modemnya *Huawei* atau *selain Huawei* (ZTE / Fiberhome) Kak?

Jawab:
- Ketik *Huawei* jika modemnya Huawei 5V5 / HG8245
- Ketik *Bukan Huawei* jika modemnya ZTE / Fiberhome / lainnya

Biar ARA jelaskan sesuai modemnya ya Kak, karena beda cara & password loginnya 🙏{DISCLAIMER}"""

    # Jawaban jika user jawab "huawei" saja
    if pc.strip() == "huawei":
        return f"""Baik Kak {nama}, ini cara untuk modem *Huawei* 📶

1. Buka browser ketik *192.168.100.1*
2. Username: *root*
   Password: *root1234*
   (semua huruf kecil ya Kak)
3. *WLAN* -> *WLAN Basic* -> ganti *SSID Name*
4. *WLAN Advanced* -> *WPA PreSharedKey* -> ganti password baru min 8 huruf
5. Klik *Apply*

Berhasil Kak?{DISCLAIMER}"""

    if pc.strip() in ["bukan huawei","bukan","zte","fiberhome","selain huawei"]:
        return f"""Baik Kak {nama}, ini cara untuk modem *selain Huawei* (ZTE/Fiberhome) 📶

1. Buka browser ketik *192.168.1.1*
2. Username: *user*
   Password: *user*
   (semua huruf kecil ya Kak)
3. *Network* -> *WLAN* -> *SSID Settings* -> ganti nama wifi
4. *Security* -> *WPA Passphrase* -> ganti password baru min 8 huruf
5. Klik *Save/Apply*

Berhasil Kak?{DISCLAIMER}"""

    billing=is_billing_question(pesan_customer)
    hasil_internet=None
    if not billing and perlu_cari_internet(pesan_customer):
        hasil_internet=cari_di_internet(pesan_customer)

    if billing:
        system_prompt=f"Kamu ARA AraNet. User Kak {nama}. INI TAGIHAN, kasih link https://wiku.app/member/223825251. Pesan: \"{pesan_customer}\""
    elif hasil_internet:
        system_prompt=f"Kamu ARA AI AraNet. Info internet: {hasil_internet}. Pesan: \"{pesan_customer}\". Jawab singkat."
    else:
        system_prompt=f"""
Kamu ARA AraNet. User Kak {nama}.
HARAM SEBUT tagihan/wiku/link/bayar jika bukan soal tagihan.
Jika "jaringan gangguan ka?" atau "wifi tidak ada koneksi lampu merah" => Jawab LOS merah = kabel putus, cabut adaptor, minta ID + foto modem + shareloc. TANPA TAGIHAN.
Jawab singkat 3-4 baris.
Pesan: "{pesan_customer}"
Riwayat: {riwayat[-2:]}
"""

    messages=[{"role":"system","content":system_prompt}]
    messages.extend(riwayat[-8:])
    messages.append({"role":"user","content":pesan_customer})
    try:
        comp=client.chat.completions.create(model="openai/gpt-oss-20b", messages=messages, temperature=0.3, max_tokens=400)
        ans=comp.choices[0].message.content.strip()
        if len(ans) < 15:
            ans = f"Baik Kak {nama}, bisa dijelaskan kendala jaringannya Kak? Ada lampu merah di modem? 🙏"
        if not billing and "wiku" in ans.lower():
            ans=f"Baik Kak {nama}, untuk jaringan gangguan, bisa infokan alamatnya Kak? Ada LOS merah di modem? Coba cabut adaptor 10 detik dulu ya 🙏"
        if DISCLAIMER.strip() not in ans:
            ans = ans + DISCLAIMER
        riwayat.append({"role":"user","content":pesan_customer})
        riwayat.append({"role":"assistant","content":ans})
        CHAT_MEMORY[phone]=riwayat[-12:]
        return ans
    except Exception as e:
        print(f"AI ERROR {e}")
        if "merah" in pc or "koneksi" in pc:
            return f"Baik Kak {nama}, lampu merah LOS berarti kabel putus Kak 🙏 Coba cabut adaptor 10 detik, kalau masih merah kirim ID + Foto modem + Shareloc ya.{DISCLAIMER}"
        return f"Baik Kak {nama}, saya ARA AI masih belajar 🙏 Bisa kirim ID Pelanggan + foto modemnya Kak?{DISCLAIMER}"

@app.route('/')
def home(): return f"AraNet V16 - Tanya Jenis Modem - {len(load_learning())} belajar"
@app.route('/learning')
def lihat_belajar(): return jsonify({"total": len(load_learning()), "data": load_learning()[-20:]})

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
        if not phone or not text: return jsonify({"status":"ok"}),200
        if "wiku.app/member" in str(text) and "Halo Kak" in str(text): return jsonify({"status":"skip"}),200
        tc=str(text).strip()
        if not is_wifi_related(tc):
            print(f"BUKAN WIFI -> DIAM: {tc}")
            return jsonify({"status":"ignored"}),200
        tc_low=tc.lower()
        if tc_low in ["menu","start","ara","0","kembali"]:
            reply=f"Halo Kak {NAMA_CUSTOMER.get(phone,'')}! Saya ARA AI dari AraNet 🙏 Masih dalam proses belajar.\n\n1️⃣ Tagihan\n2️⃣ Gangguan/Lemot\n3️⃣ Pasang Baru\n4️⃣ Harga Paket{DISCLAIMER}"
        elif tc_low in ["1","2","3","4"]:
            if tc_low=="1": reply=f"Tagihan Kak 📄\nhttps://wiku.app/member/223825251\nLogin ID & Password ya.{DISCLAIMER}"
            elif tc_low=="2": reply=f"Siap Kak, apakah ada lampu merah LOS/PON di modem Kak? 🔴{DISCLAIMER}"
            elif tc_low=="3": reply=f"Pasang baru Kak 📶 Kirim Alamat + Shareloc + Foto depan rumah ya Kak 🏠{DISCLAIMER}"
            else: reply=f"Paket 10Mbps 150rb, 20Mbps 200rb, 30Mbps 250rb, 50Mbps 350rb Kak.{DISCLAIMER}"
        else:
            if tc_low in ["halo","hai","hi","halo kak","halo min"]:
                reply=f"Halo Kak {NAMA_CUSTOMER.get(phone,'')}! Saya ARA AI dari AraNet 🙏 Masih dalam proses belajar, ada yang bisa ARA bantu hari ini?{DISCLAIMER}"
            else:
                reply=tanya_ai(phone, tc)
        if reply:
            url="https://chat.api.co.id/api/v1/public/messages/send"
            headers={"Authorization": f"Bearer {API_CO_KEY}", "Content-Type": "application/json"}
            payload={"phone_number": phone, "channel": "whatsapp", "message_type": "text", "content": reply}
            requests.post(url, headers=headers, json=payload, timeout=20)
            print(f"OUT: {reply}")
    except Exception as e: print(f"ERROR {e}")
    return jsonify({"status":"ok"}),200
