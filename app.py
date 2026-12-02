from flask import Flask, request, jsonify
from groq import Groq
import requests
import os
import re

app = Flask(__name__)
GROQ_KEY = os.environ.get("GROQ_API_KEY","").strip()
client = Groq(api_key=GROQ_KEY) if GROQ_KEY else None
API_CO_KEY = os.environ.get("API_CO_ID_KEY","").strip()

CHAT_MEMORY = {}
NAMA_CUSTOMER = {}

WIFI_KEYWORDS = [
    "wifi","internet","tagihan","bayar","lemot","lambat","lelet","buffering","lag","ping",
    "los","pon","merah","modem","router","sinyal","jaringan","konek","tersambung",
    "password","sandi","ssid","nama wifi","ganti nama","lupa password",
    "paket","mbps","kecepatan","promo","harga","pasang","daftar","langganan","berlangganan",
    "wiku","bill","bayar","lunas","isolir","blokir",
    "gangguan","putus","mati","tidak ada internet","hilang","rusak","error",
    "pindah","pindah rumah","pindah alamat","coverage","tercover","area","alamat","foto rumah","shareloc",
    "teknisi","aranet","nurul","id pelanggan","pelanggan"
]

def is_wifi_related(pesan):
    p = pesan.lower()
    # Kata yang tetap dianggap nyambung karena lanjutan troubleshooting
    if p.strip() in ["halo","hai","hi","halo kak","halo min","menu","1","2","3","4","5","tdk ada","tidak ada","ada","sudah","belum","oke","ok","ya","tidak","ga ada","merah","pagi","siang","assalamualaikum","waalaikumsalam"]:
        return True
    # Jika ada 1 kata kunci wifi, anggap wifi
    for kw in WIFI_KEYWORDS:
        if kw in p:
            return True
    return False

def cari_nama(pesan):
    m = re.search(r"nama sy ([a-z]{3,15})", pesan.lower())
    return m.group(1).title() if m else None

def tanya_ai(phone, pesan_customer):
    if not client: return None
    nb = cari_nama(pesan_customer)
    if nb: NAMA_CUSTOMER[phone]=nb
    nama = NAMA_CUSTOMER.get(phone,"")
    riwayat = CHAT_MEMORY.get(phone,[])

    pc = pesan_customer.lower().strip()
    if pc in ["tdk ada","tidak ada","ga ada","gak ada","tidak","tdk"]:
        return f"Oke Kak {nama} 👍\nCoba cabut adaptor modem 10 detik lalu colok lagi ya, tunggu 2 menit.\nSudah normal kembali Kak?"
    if pc in ["ada","ada kak","merah","los merah","ya ada"]:
        return f"Baik Kak {nama}, kalau LOS merah berarti kabel putus 🙏\nCoba cabut colok adaptor dulu, jangan tekuk kabel kuning.\nKalau masih merah, kirim ID + Shareloc + Foto modem ya."

    system_prompt = f"""
Kamu ARA dari AraNet. User Kak {nama}.
Link: https://wiku.app/member/223825251
Paket: 10Mbps 150rb, 20Mbps 200rb, 30Mbps 250rb, 50Mbps 350rb

Aturan: Lemot= Tanya LOS -> cabut adaptor -> minta ID. Tagihan=link wiku. Pasang=Alamat+Shareloc+Foto Rumah. Singkat 2-4 baris.
Pesan: "{pesan_customer}"
Riwayat: {riwayat[-2:]}
"""
    messages = [{"role":"system","content":system_prompt}]
    messages.extend(riwayat[-10:])
    messages.append({"role":"user","content":pesan_customer})
    try:
        comp = client.chat.completions.create(model="openai/gpt-oss-20b", messages=messages, temperature=0.3, max_tokens=350)
        ans = comp.choices[0].message.content
        riwayat.append({"role":"user","content":pesan_customer})
        riwayat.append({"role":"assistant","content":ans})
        CHAT_MEMORY[phone]=riwayat[-14:]
        return ans
    except Exception as e:
        print(f"AI ERROR {e}")
        return None

@app.route('/')
def home(): return "AraNet V10 - Diam Jika Bukan WIFI"

@app.route('/webhook', methods=['GET','POST'])
def webhook():
    if request.method=='GET': return request.args.get('hub.challenge') or "ok", 200
    try:
        data = request.get_json(force=True)
        phone=text=None
        if isinstance(data, dict) and 'data' in data:
            d=data['data']
            phone=d.get('customer_phone') or d.get('from')
            txt_obj=d.get('text')
            text=txt_obj.get('body') if isinstance(txt_obj, dict) else d.get('content') or txt_obj
        
        if not phone or not text: return jsonify({"status":"ok"}),200
        
        # Cegah loop bot
        if "wiku.app/member" in str(text) and "Halo Kak" in str(text):
            return jsonify({"status":"skip"}),200

        tc=str(text).strip()
        tc_low=tc.lower()
        print(f"INCOMING: {tc}")

        # === FILTER KERAS: JIKA BUKAN WIFI, DIAM, TIDAK JAWAB APA-APA ===
        if not is_wifi_related(tc):
            print(f"BUKAN WIFI -> DIAM, TIDAK JAWAB: {tc}")
            return jsonify({"status":"ignored - not wifi"}),200

        # Jika WIFI, baru jawab
        if tc_low in ["menu","start","ara","0","kembali"]:
            reply=f"Halo Kak {NAMA_CUSTOMER.get(phone,'')}! Saya ARA dari AraNet 🙏\n\n1️⃣ Tagihan\n2️⃣ Gangguan/Lemot\n3️⃣ Pasang Baru\n4️⃣ Harga Paket"
        elif tc_low in ["1","2","3","4"]:
            if tc_low=="1": reply="Tagihan Kak 📄\nhttps://wiku.app/member/223825251\nLogin ID & Password ya."
            elif tc_low=="2": reply="Siap Kak, apakah ada lampu merah LOS/PON di modem Kak? 🔴"
            elif tc_low=="3": reply="Pasang baru Kak 📶 Kirim Alamat + Shareloc + Foto depan rumah ya Kak 🏠"
            else: reply="Paket 10Mbps 150rb, 20Mbps 200rb, 30Mbps 250rb, 50Mbps 350rb Kak."
        else:
            if tc_low in ["halo","hai","hi","halo kak","halo min","pagi","siang"]:
                reply = f"Halo Kak {NAMA_CUSTOMER.get(phone,'')}! Saya ARA dari AraNet 🙏 Ada yang bisa ARA bantu hari ini?"
            else:
                reply = tanya_ai(phone, tc) or None
                if not reply:
                    # Jika AI gagal tapi ini soal wifi, baru lempar admin
                    reply = "Baik Kak, untuk ini ARA hubungkan ke Admin kami ya 🙏 Admin akan segera melayani anda."

        # Kirim balasan hanya jika ada reply
        if reply:
            url="https://chat.api.co.id/api/v1/public/messages/send"
            headers={"Authorization": f"Bearer {API_CO_KEY}", "Content-Type": "application/json"}
            payload={"phone_number": phone, "channel": "whatsapp", "message_type": "text", "content": reply}
            requests.post(url, headers=headers, json=payload, timeout=20)
            print(f"OUTGOING (WIFI): {reply}")

    except Exception as e:
        print(f"ERROR {e}")
    return jsonify({"status":"ok"}),200
