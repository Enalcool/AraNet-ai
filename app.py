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
    "wifi","internet","lemot","lambat","lelet","buffering","lag","ping",
    "los","pon","merah","modem","router","sinyal","jaringan","konek","tersambung",
    "password","sandi","ssid","nama wifi","paswot","paswod",
    "paket","mbps","kecepatan","promo","harga","pasang","daftar","langganan",
    "gangguan","putus","mati","tidak ada internet","hilang","rusak","error",
    "pindah","coverage","area","alamat","foto rumah","shareloc","teknisi","aranet","id pelanggan"
]

BILLING_KEYWORDS = ["tagihan","bayar","wiku","bill","lunas","jatuh tempo","isolir","bayarnya","pembayaran"]

def is_wifi_related(pesan):
    p = pesan.lower()
    if p.strip() in ["halo","hai","hi","halo kak","menu","1","2","3","4","tdk ada","tidak ada","ada","sudah","belum","belum","oke","ok","ya","tidak","ga ada","merah","pagi","siang"]:
        return True
    for kw in WIFI_KEYWORDS + BILLING_KEYWORDS:
        if kw in p:
            return True
    return False

def is_billing_question(pesan):
    p = pesan.lower()
    return any(k in p for k in BILLING_KEYWORDS)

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

    # Lanjutan gangguan
    if pc in ["tdk ada","tidak ada","ga ada","gak ada","tidak","tdk","nggak ada"]:
        return f"Oke Kak {nama} 👍\nCoba cabut adaptor modem 10 detik lalu colok lagi ya, tunggu 2 menit sampai lampu hijau semua.\nSudah normal kembali Kak?"
    if pc in ["ada","ada kak","merah","los merah","ya ada","pon merah"]:
        return f"Baik Kak {nama}, kalau LOS merah berarti kabel putus 🙏\nJangan tekuk kabel kuning kecil ya. Coba cabut colok adaptor dulu.\nKalau masih merah, kirim ID + Shareloc + Foto modem ya."
    if pc == "belum":
        return f"Baik Kak {nama}, kalau masih belum normal, boleh kirim ID Pelanggan Kak? Nanti teknisi cek dari pusat ya 🙏"

    # Tentukan apakah ini soal tagihan atau bukan
    billing = is_billing_question(pesan_customer)

    if billing:
        system_prompt = f"""
Kamu ARA AraNet. User Kak {nama}.
INI PERTANYAAN TAGIHAN, baru boleh kasih link.
Jawab: Tagihan bisa cek di https://wiku.app/member/223825251 Login ID & Password.
Jangan bahas gangguan.
Pesan: "{pesan_customer}"
"""
    else:
        system_prompt = f"""
Kamu ARA AraNet. User Kak {nama}.
INI BUKAN SOAL TAGIHAN! HARAM SEBUT KATA: tagihan, bayar, wiku, link, bill, pembayaran, https://wiku.
JIKA KAMU SEBUT TAGIHAN/WIKU/LINK, KAMU SALAH BESAR!

Tugas hanya jawab soal jaringan/gangguan/wifi/pasword.

Aturan:
- Jika tanya "jaringan gangguan ka?": Jawab cek area + tanya LOS + minta ID, JANGAN SEBUT TAGIHAN.
- Jika "ganti paswot wifi": Jawab butuh ID + password baru minimal 8 huruf.
- Jika "kamu dimana": Jawab "Saya ARA bot AraNet Kak, siap bantu 24 jam 🙏"
- Jawab singkat 2-3 baris, ramah.

Pesan: "{pesan_customer}"
Riwayat: {riwayat[-2:]}
"""

    messages = [{"role":"system","content":system_prompt}]
    messages.extend(riwayat[-8:])
    messages.append({"role":"user","content":pesan_customer})
    try:
        comp = client.chat.completions.create(model="openai/gpt-oss-20b", messages=messages, temperature=0.2, max_tokens=300)
        ans = comp.choices[0].message.content
        
        # FILTER KERAS: Jika bukan pertanyaan tagihan tapi AI masih nyebut tagihan/wiku, HAPUS dan ganti
        if not billing:
            low = ans.lower()
            if "wiku" in low or "tagihan" in low or "https://" in low or "bayar" in low or "bill" in low:
                # Paksa ganti jadi jawaban gangguan yang benar
                if "gangguan" in pc or "jaringan" in pc:
                    ans = f"Baik Kak {nama}, untuk jaringan gangguan, bisa diinfokan alamatnya Kak? Saat ini aman atau ada LOS merah di modem? Coba cabut adaptor 10 detik dulu ya 🙏"
                elif "paswot" in pc or "password" in pc or "sandi" in pc:
                    ans = f"Bisa ganti paswot wifi Kak {nama} 🙏 Kirim ID Pelanggan + Password baru yang diinginkan (minimal 8 huruf) + Nama wifi baru ya."
                elif "dimana" in pc:
                    ans = f"Saya ARA bot AraNet Kak {nama} 🙏 Siap bantu 24 jam untuk wifi. Ada yang bisa ARA bantu?"
                else:
                    ans = f"Baik Kak {nama}, bisa dijelaskan kendala jaringannya Kak? Ada lampu merah LOS di modem? 🙏"

        riwayat.append({"role":"user","content":pesan_customer})
        riwayat.append({"role":"assistant","content":ans})
        CHAT_MEMORY[phone]=riwayat[-12:]
        return ans
    except Exception as e:
        print(f"AI ERROR {e}")
        return None

@app.route('/')
def home(): return "AraNet V11 - No Tagihan Nyasar"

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
        if "wiku.app/member" in str(text) and "Halo Kak" in str(text):
            return jsonify({"status":"skip"}),200

        tc=str(text).strip()
        print(f"IN: {tc}")

        if not is_wifi_related(tc):
            print(f"BUKAN WIFI -> DIAM: {tc}")
            return jsonify({"status":"ignored"}),200

        tc_low=tc.lower()
        if tc_low in ["menu","start","ara","0","kembali"]:
            reply=f"Halo Kak {NAMA_CUSTOMER.get(phone,'')}! Saya ARA dari AraNet 🙏\n\n1️⃣ Tagihan\n2️⃣ Gangguan/Lemot\n3️⃣ Pasang Baru\n4️⃣ Harga Paket"
        elif tc_low in ["1","2","3","4"]:
            if tc_low=="1": reply="Tagihan Kak 📄\nhttps://wiku.app/member/223825251\nLogin ID & Password ya."
            elif tc_low=="2": reply="Siap Kak, apakah ada lampu merah LOS/PON di modem Kak? 🔴"
            elif tc_low=="3": reply="Pasang baru Kak 📶 Kirim Alamat + Shareloc + Foto depan rumah ya Kak 🏠"
            else: reply="Paket 10Mbps 150rb, 20Mbps 200rb, 30Mbps 250rb, 50Mbps 350rb Kak."
        else:
            if tc_low in ["halo","hai","hi","halo kak","halo min"]:
                reply = f"Halo Kak {NAMA_CUSTOMER.get(phone,'')}! Saya ARA dari AraNet 🙏 Ada yang bisa ARA bantu hari ini?"
            else:
                reply = tanya_ai(phone, tc)

        if reply:
            # Final filter anti tagihan nyasar
            if not is_billing_question(tc):
                if "wiku" in reply.lower() or "https://wiku" in reply.lower():
                    reply = reply.split("https")[0].strip()  # buang link jika kepleset
                    if len(reply) < 10:
                        reply = f"Baik Kak, untuk jaringan gangguan bisa infokan alamat + cek LOS merah di modem ya Kak? 🙏"

            url="https://chat.api.co.id/api/v1/public/messages/send"
            headers={"Authorization": f"Bearer {API_CO_KEY}", "Content-Type": "application/json"}
            payload={"phone_number": phone, "channel": "whatsapp", "message_type": "text", "content": reply}
            requests.post(url, headers=headers, json=payload, timeout=20)
            print(f"OUT: {reply}")
    except Exception as e:
        print(f"ERROR {e}")
    return jsonify({"status":"ok"}),200
