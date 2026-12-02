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

KNOWLEDGE = """
Link Bayar: https://wiku.app/member/223825251
Pasang Baru: Butuh Alamat + Shareloc + Foto Rumah (TANPA PATOKAN)
Paket: 10Mbps 150rb, 20Mbps 200rb, 30Mbps 250rb, 50Mbps 350rb
"""

def is_bot_active(): return True

def cari_nama(pesan):
    m = re.search(r"nama sy ([a-z]{3,15})", pesan.lower())
    return m.group(1).title() if m else None

def tanya_ai(phone, pesan_customer):
    if not client: return None
    nb = cari_nama(pesan_customer)
    if nb: NAMA_CUSTOMER[phone]=nb
    nama = NAMA_CUSTOMER.get(phone,"")
    riwayat = CHAT_MEMORY.get(phone,[])

    # --- LOGIKA MANUAL ANTI TIDAK NYAMBUNG ---
    pc = pesan_customer.lower().strip()
    
    # Jika jawab LOS
    if pc in ["tdk ada","tidak ada","ga ada","gak ada","tidak","tdk","nggak ada","tidak ada kak"]:
        return f"Oke Kak {nama} 👍\nCoba cabut adaptor modem 10 detik lalu colok lagi ya, tunggu 2 menit sampai lampu hijau semua.\nSudah normal kembali Kak?"
    
    if pc in ["ada","ada kak","merah","los merah","ya ada","pon merah"]:
        return f"Baik Kak {nama}, kalau LOS merah berarti kabel putus / belum kencang 🙏\nJangan tekuk kabel kuning kecil ya. Coba cabut colok adaptor dulu.\nKalau masih merah, kirim ID Pelanggan + Shareloc + Foto modem ya, teknisi meluncur."

    if "sudah" in pc and ("cabut" in pc or "restart" in pc or "masih lemot" in pc or "tetap" in pc):
        return f"Baik Kak {nama}, kalau sudah restart masih lemot, ARA catat ya 🙏\nBoleh kirim ID Pelanggan Kak? Nanti teknisi cek dari pusat dan ke lokasi jika perlu."

    system_prompt = f"""
Kamu ARA dari AraNet. User Kak {nama}.
KNOWLEDGE: {KNOWLEDGE}

ATURAN:
- Jika user bilang Halo/Hai: Wajib perkenalan "Halo Kak! Saya ARA dari AraNet 🙏"
- Jika lemot: JANGAN kasih link tagihan. Urutan: tanya LOS merah -> cabut adaptor -> tes 1 HP -> minta ID
- Jika tagihan: baru kasih link wiku
- Jika pasang baru: Minta Alamat + Shareloc + Foto rumah (tanpa patokan)
- Jika tidak paham / aneh / diluar SOP: Jawab "Baik Kak, untuk ini ARA hubungkan ke Admin kami ya 🙏 Admin respon jam 08.00 WITA. Boleh tinggalkan ID Pelanggan?"
- Jawab singkat 2-4 baris, ramah.

Pesan: "{pesan_customer}"
Riwayat: {riwayat[-3:]}
"""

    messages = [{"role":"system","content":system_prompt}]
    messages.extend(riwayat[-10:])
    messages.append({"role":"user","content":pesan_customer})
    try:
        comp = client.chat.completions.create(model="openai/gpt-oss-20b", messages=messages, temperature=0.4, max_tokens=350)
        ans = comp.choices[0].message.content
        riwayat.append({"role":"user","content":pesan_customer})
        riwayat.append({"role":"assistant","content":ans})
        CHAT_MEMORY[phone]=riwayat[-14:]
        return ans
    except Exception as e:
        print(f"AI ERROR {e}")
        return None

@app.route('/')
def home(): return "AraNet V6 Anti Gagal Paham"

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
        
        # CEGAH LOOP: Jangan balas pesan yang berisi link bot sendiri
        if "wiku.app/member" in str(text) and "Halo Kak" in str(text):
            return jsonify({"status":"skip self"}),200

        tc=str(text).strip().lower()
        print(f"INCOMING from {phone}: {text}") # Biar kelihatan mana pertanyaan pelanggan

        if tc in ["menu","start","ara","0","kembali"]:
            reply=f"Halo Kak {NAMA_CUSTOMER.get(phone,'')}! Saya ARA dari AraNet 🙏\n\n1️⃣ Tagihan\n2️⃣ Gangguan/Lemot\n3️⃣ Pasang Baru\n4️⃣ Harga Paket\n5️⃣ Admin"
        elif tc in ["1","2","3","4","5"]:
            if tc=="1": reply="Tagihan Kak 📄\nhttps://wiku.app/member/223825251\nLogin ID & Password ya."
            elif tc=="2": reply="Siap Kak, apakah ada lampu merah LOS/PON di modem Kak? 🔴"
            elif tc=="3": reply="Pasang baru Kak 📶 Kirim Alamat + Shareloc + Foto depan rumah ya Kak 🏠"
            elif tc=="4": reply="Paket 10Mbps 150rb, 20Mbps 200rb, 30Mbps 250rb, 50Mbps 350rb Kak."
            else: reply="Siap Kak, ARA hubungkan ke Admin ya 🙏"
        else:
            # LOGIKA MANUAL DULU, BARU AI
            manual = None
            low = tc
            if low in ["halo","hai","hi","halo kak","halo min","pagi","siang"]:
                manual = f"Halo Kak {NAMA_CUSTOMER.get(phone,'')}! Saya ARA dari AraNet 🙏 Ada yang bisa ARA bantu hari ini?"
            else:
                # Cek jawaban pendek LOS
                if low in ["tdk ada","tidak ada","ga ada","tidak","ada","merah"]:
                    manual = tanya_ai(phone, text)  # akan kena logic manual di dalam tanya_ai
            
            if manual:
                reply = manual
            else:
                ai_reply = tanya_ai(phone, text)
                reply = ai_reply if ai_reply else "Baik Kak, untuk ini ARA hubungkan ke Admin kami ya 🙏 Admin akan respon jam 08.00 WITA."

        print(f"OUTGOING to {phone}: {reply}") # Ini jawaban AI
        url="https://chat.api.co.id/api/v1/public/messages/send"
        headers={"Authorization": f"Bearer {API_CO_KEY}", "Content-Type": "application/json"}
        payload={"phone_number": phone, "channel": "whatsapp", "message_type": "text", "content": reply}
        requests.post(url, headers=headers, json=payload, timeout=20)
    except Exception as e:
        print(f"ERROR {e}")
    return jsonify({"status":"ok"}),200
