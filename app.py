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
    "los","pon","merah","modem","router","sinyal","jaringan","konek","tersambung",
    "password","sandi","ssid","nama wifi","paswot","paswod","pasword",
    "paket","mbps","kecepatan","promo","harga","pasang","daftar","langganan",
    "gangguan","putus","mati","tidak ada internet","hilang","rusak","error",
    "pindah","coverage","area","alamat","foto rumah","shareloc","teknisi","aranet","id pelanggan","isolir"
]
BILLING_KEYWORDS = ["tagihan","bayar","wiku","bill","lunas","jatuh tempo","pembayaran"]

# Kata yang BERHUBUNGAN DENGAN KONDISI ARANET -> JANGAN CARI INTERNET
ARANET_KEYWORDS = ["tagihan","wiku","aranet","pasang baru","coverage","tercover","area","alamat","id pelanggan","teknisi","promo aranet","harga paket","bayar","isolir"]

DISCLAIMER = "\n\n🤖 _ARA AI masih dalam proses belajar, jika ada yang kurang sesuai bisa langsung tanyakan ke Admin ya_ 🙏"

# === FUNGSI BARU: AI CARI DI INTERNET SENDIRI ===
def cari_di_internet(query):
    """AI cari jawaban umum wifi di internet, bukan soal AraNet"""
    try:
        # Pakai DuckDuckGo (gratis, tanpa API key)
        url = f"https://api.duckduckgo.com/?q={quote(query + ' wifi jaringan router')}&format=json&no_html=1&skip_disambig=1"
        res = requests.get(url, timeout=8)
        data = res.json()
        hasil = ""
        if data.get("AbstractText"):
            hasil += data["AbstractText"] + "\n"
        if data.get("RelatedTopics"):
            for t in data["RelatedTopics"][:2]:
                if isinstance(t, dict) and "Text" in t:
                    hasil += t["Text"] + "\n"
        if hasil.strip():
            print(f"INTERNET SEARCH FOUND: {query} -> {hasil[:100]}")
            return hasil.strip()[:1000]
    except Exception as e:
        print(f"SEARCH ERROR: {e}")
    return None

def perlu_cari_internet(pesan):
    """Cek apakah ini soal umum yang perlu cari internet atau soal AraNet"""
    p = pesan.lower()
    # Jika soal AraNet -> JANGAN cari internet
    if any(k in p for k in ARANET_KEYWORDS):
        return False
    # Jika soal pengetahuan umum wifi -> CARI INTERNET
    kata_umum = ["apa itu","apa arti","kenapa","mengapa","bagaimana cara","cara","pengertian","fungsi","apa bedanya","bedanya","solusi","tips","penyebab"]
    if any(k in p for k in kata_umum):
        return True
    # Jika tanya soal router/modem umum
    if "router" in p or "tp-link" in p or "tplink" in p or "zte" in p or "huawei" in p:
        return True
    return False

def load_learning():
    try:
        if os.path.exists(LEARN_FILE):
            with open(LEARN_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
    except: pass
    return []

def save_learning(pesan, kategori):
    try:
        data = load_learning()
        if any(d["pesan"].lower() == pesan.lower() for d in data[-50:]): return
        data.append({"tanggal": datetime.now().strftime("%Y-%m-%d %H:%M"), "pesan": pesan, "kategori": kategori})
        data = data[-200:]
        with open(LEARN_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except: pass

def get_kategori(pesan):
    p=pesan.lower()
    if any(k in p for k in BILLING_KEYWORDS): return "TAGIHAN"
    if "paswot" in p or "password" in p: return "GANTI_PASSWORD"
    if "pasang" in p or "coverage" in p: return "PASANG_BARU"
    if "los" in p or "merah" in p: return "LOS_MERAH"
    if "lemot" in p or "gangguan" in p or "jaringan" in p: return "GANGGUAN_LEMOT"
    return "WIFI_UMUM"

def is_wifi_related(pesan):
    p=pesan.lower()
    if p.strip() in ["halo","hai","hi","halo kak","menu","1","2","3","4","tdk ada","tidak ada","ada","sudah","belum","oke","ok","ya","tidak","ga ada","merah","pagi","siang"]: return True
    return any(kw in p for kw in WIFI_KEYWORDS + BILLING_KEYWORDS + ["apa itu","kenapa","bagaimana","cara","mengapa","router"])

def is_billing_question(pesan):
    return any(k in pesan.lower() for k in BILLING_KEYWORDS)

def cari_nama(pesan):
    m=re.search(r"nama sy ([a-z]{3,15})", pesan.lower())
    return m.group(1).title() if m else None

def tanya_ai(phone, pesan_customer):
    if not client: return None
    nb=cari_nama(pesan_customer)
    if nb: NAMA_CUSTOMER[phone]=nb
    nama=NAMA_CUSTOMER.get(phone,"")
    riwayat=CHAT_MEMORY.get(phone,[])
    pc=pesan_customer.lower().strip()

    if is_wifi_related(pesan_customer) and len(pesan_customer) > 5:
        save_learning(pesan_customer, get_kategori(pesan_customer))

    if pc in ["tdk ada","tidak ada","ga ada","gak ada","tidak","tdk"]:
        return f"Oke Kak {nama} 👍\nCoba cabut adaptor modem 10 detik lalu colok lagi ya, tunggu 2 menit sampai lampu hijau semua.\nSudah normal kembali Kak?{DISCLAIMER}"
    if pc in ["ada","ada kak","merah","los merah","ya ada","pon merah"]:
        return f"Baik Kak {nama}, kalau LOS merah berarti kabel putus 🙏\nJangan tekuk kabel kuning kecil ya. Coba cabut colok adaptor dulu.\nKalau masih merah, kirim ID + Shareloc + Foto modem ya.{DISCLAIMER}"

    billing=is_billing_question(pesan_customer)

    # === AI BERPIKIR MANDIRI: CARI DI INTERNET JIKA SOAL UMUM ===
    hasil_internet = None
    if not billing and perlu_cari_internet(pesan_customer):
        hasil_internet = cari_di_internet(pesan_customer)
        print(f"AI SEARCH INTERNET: {pesan_customer} -> {'DAPAT' if hasil_internet else 'TIDAK DAPAT'}")

    if billing:
        system_prompt=f"Kamu ARA AraNet. User Kak {nama}. INI TAGIHAN, kasih link https://wiku.app/member/223825251. Pesan: \"{pesan_customer}\""
    elif hasil_internet:
        system_prompt=f"""
Kamu ARA AI AraNet. User Kak {nama}.
Kamu sudah mencari di internet dan menemukan ini:
INFO INTERNET: {hasil_internet}

Tugas: Jelaskan dengan bahasa sederhana, singkat 2-4 baris, dalam konteks wifi rumahan. Jangan sebut tagihan/wiku/link AraNet. Jangan bilang ini dari internet, jawab saja seperti kamu tahu.
Jika info internet tidak relevan dengan AraNet, tetap jawab umum saja.
Pesan pelanggan: "{pesan_customer}"
"""
    else:
        system_prompt=f"""
Kamu ARA AraNet. User Kak {nama}.
HARAM SEBUT tagihan/wiku/link/bayar jika bukan soal tagihan.
Jika "jaringan gangguan ka?" => cek alamat + LOS + minta ID, TANPA TAGIHAN.
Jika "kamu dimana" => "Saya ARA AI bot AraNet, masih belajar 24 jam 🙏"
Jawab singkat 2-3 baris. Jangan tambah disclaimer.
Pesan: "{pesan_customer}"
Riwayat: {riwayat[-2:]}
"""

    messages=[{"role":"system","content":system_prompt}]
    messages.extend(riwayat[-8:])
    messages.append({"role":"user","content":pesan_customer})
    try:
        comp=client.chat.completions.create(model="openai/gpt-oss-20b", messages=messages, temperature=0.4, max_tokens=350)
        ans=comp.choices[0].message.content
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
        return None

@app.route('/')
def home(): return f"AraNet V14 - AI Bisa Cari Internet - {len(load_learning())} belajar"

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
