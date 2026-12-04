from flask import Flask, request, jsonify
from groq import Groq
import requests
import os
import re
import json
import time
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
PAUSED = {}
ADMIN_LAST_REPLY = {}
BOT_SENT = {}

WIFI_KEYWORDS = [
    "wifi","internet","lemot","lambat","lelet","buffering","lag","ping",
    "los","pon","merah","modem","router","sinyal","jaringan","konek","koneksi","tersambung",
    "password","sandi","ssid","nama wifi","paswot","paswod","pasword","huawei","5v5","hg8245","hg8145","zte","fiberhome","5g",
    "paket","mbps","kecepatan","promo","harga","pasang","daftar","langganan",
    "gangguan","putus","mati","tidak ada internet","hilang","rusak","error","lampu",
    "pindah","coverage","area","alamat","foto rumah","shareloc","teknisi","aranet","id pelanggan",
    "bukan","merek","merk","lain","ya","tidak","tdk","buka","pendaftaran","biaya"
]
BILLING_KEYWORDS = ["tagihan","bayar","wiku","bill","lunas","jatuh tempo","pembayaran"]
ARANET_KEYWORDS = ["tagihan","wiku","aranet","pasang baru","pasang wifi","pasang","coverage","tercover","id pelanggan","teknisi","promo aranet","harga paket","bayar","pendaftaran","biaya perbulan","berapa biaya"]

DISCLAIMER = "\n\n🤖 _ARA AI masih dalam proses belajar, jika ada yang kurang sesuai bisa langsung tanyakan ke Admin ya_ 🙏"

def is_huawei_fuzzy(pesan):
    p = pesan.lower()
    if re.search(r"(bukan|buka)\s+hu?a?wa?i?", p): return False
    typos = ["huawei","huawai","huwai","hauwei","huwaei","hawuei","huawe","huwawai"]
    for typo in typos:
        if typo in p and "bukan" not in p and "buka" not in p: return True
    words = re.findall(r"[a-z0-9]+", p)
    for w in words:
        if len(w) >= 4:
            matches = get_close_matches(w, ["huawei"], n=1, cutoff=0.75)
            if matches and "bukan" not in p: return True
    return False

def is_non_huawei_fuzzy(pesan):
    p = pesan.lower()
    if re.search(r"(bukan|buka)\s+hu?a?w?a?i?", p): return True
    if "merek lain" in p or "merk lain" in p: return True
    if "selain huawei" in p or "selain huawai" in p: return True
    if "zte" in p or "fiberhome" in p: return True
    if p.strip() in ["bukan","tidak","tdk","ga","gak","no","buka","bukan huawai","merek lain","merk lain","lain","lainnya","bukan huawei","buka huawai"]: return True
    return False

def is_pasang_baru(pesan):
    p = pesan.lower()
    keywords = ["pasang wifi","pasang baru","mau pasang","ingin pasang","daftar wifi","pasang dirumah","pasang di rumah","pendaftaran","biaya pasang","berapa biaya","biaya perbulan","biaya bulanan","harga pasang"]
    return any(k in p for k in keywords)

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
    if is_pasang_baru(p): return "PASANG_BARU"
    if any(k in p for k in BILLING_KEYWORDS): return "TAGIHAN"
    if "paswot" in p or "password" in p: return "GANTI_PASSWORD"
    if "los" in p or "merah" in p or "lampu" in p: return "LOS_MERAH"
    if "lemot" in p or "gangguan" in p or "koneksi" in p: return "GANGGUAN_LEMOT"
    return "WIFI_UMUM"

def is_wifi_related(pesan):
    p=pesan.lower()
    if is_pasang_baru(p): return True
    if is_huawei_fuzzy(p) or is_non_huawei_fuzzy(p): return True
    if p.strip() in ["halo","hai","hi","halo kak","menu","1","2","3","4","tdk ada","tidak ada","ada","sudah","belum","oke","ok","ya","tidak","ga ada","merah","pagi","siang","belum","huawei","bukan huawei","huawai","huwai","bukan","merek lain","ya","tidak","buka","buka huawai","pasang wifi","mau pasang"]: return True
    return any(kw in p for kw in WIFI_KEYWORDS + BILLING_KEYWORDS)

def is_billing_question(pesan): return any(k in pesan.lower() for k in BILLING_KEYWORDS)
def cari_nama(pesan):
    m=re.search(r"nama sy ([a-z]{3,15})", pesan.lower())
    return m.group(1).title() if m else None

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

def tanya_ai(phone, pesan_customer):
    if not client: return None
    nb=cari_nama(pesan_customer)
    if nb: NAMA_CUSTOMER[phone]=nb
    nama=NAMA_CUSTOMER.get(phone,"")
    riwayat=CHAT_MEMORY.get(phone,[])
    state = CHAT_STATE.get(phone, "")
    pc=pesan_customer.lower()
    original_text = pesan_customer.strip()

    if is_wifi_related(pesan_customer) and len(pesan_customer) > 5:
        save_learning(pesan_customer, get_kategori(pesan_customer))

    if is_pasang_baru(pc):
        CHAT_STATE[phone] = ""
        return get_pasang_baru_guide(nama)

    if state == "awaiting_modem_type":
        if is_non_huawei_fuzzy(pc) or pc.strip() in ["bukan","tidak","tdk","gak","ga","no","buka","lain","merek lain","merk lain"]:
            CHAT_STATE[phone] = ""
            typo_note = ""
            if "buka" in pc: typo_note = f'(Oke Kak, "{original_text}" maksudnya *bukan Huawei* ya 😉)\n\n'
            if "merek lain" in pc or "merk lain" in pc: typo_note = f'(Oke Kak, "{original_text}" berarti *selain Huawei* ya 😉)\n\n'
            return get_non_huawei_guide(nama, typo_note)
        if is_huawei_fuzzy(pc) or pc.strip() in ["ya","iya","huawei","huawai","y","yes","huawai"]:
            CHAT_STATE[phone] = ""
            typo_note = ""
            if "huawai" in pc or "huwawai" in pc: typo_note = f'(Maksud Kak "{original_text}" itu *Huawei* ya 😉)\n\n'
            return get_huawei_guide(nama, typo_note)

    if is_non_huawei_fuzzy(pc):
        if any(k in pc for k in ["paswot","password","caranya","cara","gimana","bagaimana","ganti"]):
            typo_note = ""
            if re.search(r"buka\s+hu?a?w?a?i?", pc):
                typo_note = f'(Oke Kak, "{original_text}" maksudnya *bukan Huawei* ya Kak? 😉)\n\n'
            CHAT_STATE[phone] = ""
            return get_non_huawei_guide(nama, typo_note)

    if "lampu merah" in pc or "los merah" in pc or "pon merah" in pc or ("merah" in pc and ("menyala" in pc or "lampu" in pc or "modem" in pc or "koneksi" in pc)):
        CHAT_STATE[phone] = ""
        return f"Baik Kak {nama}, kalau Wifi tidak ada koneksi & ada lampu merah LOS menyala itu berarti kabel fiber putus / sinyal hilang Kak 🙏\n\n1. Jangan tekuk kabel kuning kecil\n2. Cabut adaptor modem 10 detik, colok lagi, tunggu 2 menit\n3. Kalau masih merah, kirim ID Pelanggan + Foto modem + Shareloc ya, teknisi cek segera.{DISCLAIMER}"

    if "tdk ada" in pc or "tidak ada" in pc or pc.strip() in ["tidak","tdk","ga ada","gak ada"]:
        if len(pc) < 25:
            return f"Oke Kak {nama} 👍\nCoba cabut adaptor modem 10 detik lalu colok lagi ya, tunggu 2 menit sampai lampu hijau semua.\nSudah normal kembali Kak?{DISCLAIMER}"

    if "paswot" in pc or "password" in pc or "pasword" in pc or "ganti sandi" in pc or "ganti nama wifi" in pc or "ganti pw" in pc:
        if is_huawei_fuzzy(pc):
            typo_note = ""
            if "huawai" in pc or "huwawai" in pc: typo_note = f'(Maksud Kak "{original_text}" itu *Huawei* ya Kak? 😉)\n\n'
            CHAT_STATE[phone] = ""
            return get_huawei_guide(nama, typo_note)
        if is_non_huawei_fuzzy(pc):
            typo_note = ""
            if "buka" in pc: typo_note = f'(Oke Kak, "{original_text}" maksudnya *bukan Huawei* ya 😉)\n\n'
            CHAT_STATE[phone] = ""
            return get_non_huawei_guide(nama, typo_note)
        CHAT_STATE[phone] = "awaiting_modem_type"
        return f"""Siap Kak {nama}, mau ganti password wifi ya 📶

Boleh tau modemnya apa Kak?

Jawab aja santai:
- *Ya / Huawei* -> Kalo modemnya Huawei (HG8145V5 / HG8245)
- *Bukan / Tidak / Merek lain* -> Kalo modemnya ZTE / Fiberhome / merek lain

Biar ARA jelasin sesuai modemnya ya Kak, soalnya beda cara loginnya 🙏{DISCLAIMER}"""

    if is_huawei_fuzzy(pc) and len(pc) < 20:
        typo_note = ""
        if pc.strip() != "huawei": typo_note = f'(Maksud Kak "{original_text}" itu *Huawei* ya Kak? 😉)\n\n'
        CHAT_STATE[phone] = ""
        return get_huawei_guide(nama, typo_note)

    if is_non_huawei_fuzzy(pc) and len(pc) < 25:
        typo_note = ""
        if "buka" in pc or "merek lain" in pc: typo_note = f'(Oke Kak, "{original_text}" itu *selain Huawei* ya 😉)\n\n'
        CHAT_STATE[phone] = ""
        last_msgs = " ".join([m.get("content","").lower() for m in riwayat[-4:]])
        if "password" in last_msgs or "paswot" in last_msgs or "modem" in last_msgs:
            return get_non_huawei_guide(nama, typo_note)
        else:
            CHAT_STATE[phone] = "awaiting_modem_type"
            return f"""Oke Kak {nama}, modemnya *bukan Huawei / merek lain* ya? 😉

Mau ganti password wifi kah Kak? Jawab *Ya* kalo iya, biar ARA jelasin caranya 🙏{DISCLAIMER}"""

    billing=is_billing_question(pesan_customer)
    if billing:
        CHAT_STATE[phone] = ""
        system_prompt=f"Kamu ARA AraNet. User Kak {nama}. INI TAGIHAN, kasih link https://wiku.app/member/223825251. Pesan: \"{pesan_customer}\""
    else:
        if "pasang" in pc or "daftar" in pc or "pendaftaran" in pc:
            CHAT_STATE[phone] = ""
            return get_pasang_baru_guide(nama)
        system_prompt=f"""
Kamu ARA AraNet. User Kak {nama}. Bahasa santai, tidak kaku.
HARAM SEBUT tagihan/wiku/link/bayar jika bukan soal tagihan.
HARAM SEBUT modem router umum jika soal pasang baru, harus pakai data resmi AraNet.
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
        if len(ans) < 15: ans = f"Baik Kak {nama}, bisa dijelaskan kendala jaringannya Kak? Ada lampu merah di modem? 🙏"
        if not billing and "wiku" in ans.lower(): ans=f"Baik Kak {nama}, untuk jaringan gangguan, bisa infokan alamatnya Kak? Ada LOS merah di modem? Coba cabut adaptor 10 detik dulu ya 🙏"
        if ("modem dan router" in ans.lower() and "pasang" in pc) or ("rp 50.000" in ans.lower() and "pasang" in pc):
            return get_pasang_baru_guide(nama)
        if DISCLAIMER.strip() not in ans: ans = ans + DISCLAIMER
        riwayat.append({"role":"user","content":pesan_customer})
        riwayat.append({"role":"assistant","content":ans})
        CHAT_MEMORY[phone]=riwayat[-12:]
        return ans
    except Exception as e:
        print(f"AI ERROR {e}")
        if is_pasang_baru(pc):
            return get_pasang_baru_guide(nama)
        return f"Baik Kak {nama}, saya ARA AI masih belajar 🙏 Bisa kirim ID Pelanggan + foto modemnya Kak?{DISCLAIMER}"

@app.route('/')
def home(): return f"AraNet V23 - Max HP Perangkat - {len(load_learning())} belajar"
@app.route('/learning')
def lihat_belajar(): return jsonify({"total": len(load_learning()), "data": load_learning()[-20:]})
@app.route('/webhook', methods=['GET','POST'])
def webhook():
    if request.method=='GET': return request.args.get('hub.challenge') or "ok", 200
    try:
        data=request.get_json(force=True)
        print(f"WEBHOOK: {str(data)[:800]}")
        evt = str(data.get('event','') or data.get('type','')).lower().strip() if isinstance(data, dict) else ""
        d_raw = data.get('data', {}) if isinstance(data, dict) else {}
        if not isinstance(d_raw, dict): d_raw = {}
        # ===== FIX PALING PENTING: CEK from vs customer_phone =====
        # Kalau from != customer_phone, berarti itu pesan dari Admin / AraNet sendiri, BUKAN dari pelanggan
        # Contoh: Admin kirim ke pelanggan, from=nomor AraNet, customer_phone=nomor pelanggan -> BEDA -> PAUSE, JANGAN BALAS
        # Kalau pelanggan kirim, from=nomor pelanggan, customer_phone=nomor pelanggan -> SAMA -> BALAS
        _from = str(d_raw.get('from') or d_raw.get('from_number') or d_raw.get('sender') or "").strip()
        _cust = str(d_raw.get('customer_phone') or d_raw.get('to') or d_raw.get('to_number') or "").strip()
        # Bersihkan + dan spasi biar bisa dibandingkan
        _from_clean = re.sub(r"\D","",_from)
        _cust_clean = re.sub(r"\D","",_cust)
        is_admin_msg = False
        if _from_clean and _cust_clean and _from_clean != _cust_clean:
            # Kalau from-nya beda dengan customer, dan from-nya bukan nomor pelanggan, itu Admin
            # Kecuali kalau ini pesan Bot sendiri yang baru dikirim, tetap dianggap Admin / jangan balas
            is_admin_msg = True
        if evt in ["message_sent","message-sent","sent","outgoing","message_outgoing"]:
            is_admin_msg = True
        # Cek field direction dll juga
        for k in ["direction","is_from_me","from_me","is_outgoing","sender_type"]:
            v = str(d_raw.get(k,'')).lower()
            if v in ["outgoing","out","sent","true","admin","me","business"]:
                if k in ["direction","is_from_me","from_me","is_outgoing","sender_type"]:
                    is_admin_msg = True
        if is_admin_msg:
            # Kalau ini pesan Bot sendiri (baru dikirim <30 detik), abaikan saja
            if _cust_clean and _cust_clean in BOT_SENT and (time.time() - BOT_SENT[_cust_clean] < 30):
                return jsonify({"status":"ignore_own_bot"}),200
            # Kalau ini pesan Admin manual, PAUSE Bot 30 menit untuk pelanggan itu, JANGAN BALAS
            target = _cust_clean if _cust_clean else _from_clean
            if target:
                PAUSED[target] = True
                ADMIN_LAST_REPLY[target] = time.time()
                # Simpan juga versi dengan 62 / 08 biar ke-detect
                if target.startswith("62"):
                    PAUSED["0"+target[2:]] = True
                    ADMIN_LAST_REPLY["0"+target[2:]] = time.time()
                if target.startswith("0"):
                    PAUSED["62"+target[1:]] = True
                    ADMIN_LAST_REPLY["62"+target[1:]] = time.time()
                print(f"AUTO-PAUSE Admin kirim pesan -> {target}, Bot DIAM")
            return jsonify({"status":"paused_admin"}),200
        # ===== AKHIR FIX =====
        phone=text=None
        if isinstance(data, dict) and 'data' in data:
            d=data['data']
            phone=d.get('customer_phone') or d.get('from')
            txt_obj=d.get('text')
            text=txt_obj.get('body') if isinstance(txt_obj, dict) else d.get('content') or txt_obj
        if not phone or not text: return jsonify({"status":"ok"}),200
        # Normalisasi nomor biar cek PAUSED kena walau format 62 / 08 beda
        phone_clean = re.sub(r"\D","",str(phone))
        phone_62 = "62"+phone_clean[1:] if phone_clean.startswith("0") else phone_clean
        phone_08 = "0"+phone_clean[2:] if phone_clean.startswith("62") else phone_clean
        if "ARA AI" in str(text) or "masih dalam proses belajar" in str(text) or "Saya ARA AI" in str(text):
            print(f"ANTI-LOOP: Pesan Bot sendiri, DIAM")
            return jsonify({"status":"skip_own_bot"}),200
        if "wiku.app/member" in str(text) and "Halo Kak" in str(text): return jsonify({"status":"skip"}),200
        tc=str(text).strip()
        tc_low_cmd = tc.lower()
        if tc_low_cmd.startswith("#ambil"):
            parts = tc.split()
            target = parts[1] if len(parts) > 1 else phone
            PAUSED[target] = True
            ADMIN_LAST_REPLY[target] = time.time()
            reply_cmd = "Siap, Bot DIAM untuk pelanggan itu. Admin lanjut manual."
            url="https://chat.api.co.id/api/v1/public/messages/send"
            headers={"Authorization": f"Bearer {API_CO_KEY}", "Content-Type": "application/json"}
            requests.post(url, headers=headers, json={"phone_number": phone, "channel": "whatsapp", "message_type": "text", "content": reply_cmd}, timeout=20)
            return jsonify({"status":"manual_pause"}),200
        if tc_low_cmd.startswith("#bot"):
            parts = tc.split()
            target = parts[1] if len(parts) > 1 else phone
            PAUSED.pop(target, None)
            ADMIN_LAST_REPLY.pop(target, None)
            reply_cmd = "Siap, Bot AKTIF lagi untuk pelanggan itu."
            url="https://chat.api.co.id/api/v1/public/messages/send"
            headers={"Authorization": f"Bearer {API_CO_KEY}", "Content-Type": "application/json"}
            requests.post(url, headers=headers, json={"phone_number": phone, "channel": "whatsapp", "message_type": "text", "content": reply_cmd}, timeout=20)
            return jsonify({"status":"manual_resume"}),200
        # Cek PAUSED dengan 2 format nomor
        for _p in [phone, phone_clean, phone_62, phone_08]:
            if _p in ADMIN_LAST_REPLY:
                if time.time() - ADMIN_LAST_REPLY[_p] < 1800:
                    print(f"PAUSED Admin baru balas, Bot DIAM untuk {phone}")
                    return jsonify({"status":"auto_paused"}),200
                else:
                    PAUSED.pop(_p, None)
                    ADMIN_LAST_REPLY.pop(_p, None)
            if _p in PAUSED:
                return jsonify({"status":"paused"}),200
        if not is_wifi_related(tc):
            print(f"BUKAN WIFI -> DIAM: {tc}")
            return jsonify({"status":"ignored"}),200
        tc_low=tc.lower()
        if tc_low in ["menu","start","ara","0","kembali"]:
            CHAT_STATE[phone] = ""
            reply=f"Halo Kak {NAMA_CUSTOMER.get(phone,'')}! Saya ARA AI dari AraNet 🙏\n\n1️⃣ Tagihan\n2️⃣ Gangguan/Lemot\n3️⃣ Pasang Baru\n4️⃣ Harga Paket{DISCLAIMER}"
        elif tc_low in ["1","2","3","4"]:
            if tc_low=="1": 
                CHAT_STATE[phone] = ""
                reply=f"Tagihan Kak 📄\nhttps://wiku.app/member/223825251\nLogin ID & Password ya.{DISCLAIMER}"
            elif tc_low=="2": 
                CHAT_STATE[phone] = ""
                reply=f"Siap Kak, apakah ada lampu merah LOS/PON di modem Kak? 🔴{DISCLAIMER}"
            elif tc_low=="3": 
                reply=get_pasang_baru_guide(NAMA_CUSTOMER.get(phone,""))
            elif tc_low=="4":
                reply=get_pasang_baru_guide(NAMA_CUSTOMER.get(phone,""))
        else:
            if tc_low in ["halo","hai","hi","halo kak","halo min"]:
                reply=f"Halo Kak {NAMA_CUSTOMER.get(phone,'')}! Saya ARA AI dari AraNet 🙏 Ada yang bisa ARA bantu hari ini?{DISCLAIMER}"
            else:
                reply=tanya_ai(phone, tc)
        if reply:
            BOT_SENT[phone] = time.time()
            BOT_SENT[phone_clean] = time.time()
            BOT_SENT[phone_62] = time.time()
            BOT_SENT[phone_08] = time.time()
            url="https://chat.api.co.id/api/v1/public/messages/send"
            headers={"Authorization": f"Bearer {API_CO_KEY}", "Content-Type": "application/json"}
            payload={"phone_number": phone, "channel": "whatsapp", "message_type": "text", "content": reply}
            requests.post(url, headers=headers, json=payload, timeout=20)
            print(f"OUT: {reply}")
    except Exception as e: print(f"ERROR {e}")
    return jsonify({"status":"ok"}),200
