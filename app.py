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
Pasang Baru: Alamat + Shareloc + Foto Rumah (TANPA PATOKAN)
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

    pc = pesan_customer.lower().strip()
    if pc in ["tdk ada","tidak ada","ga ada","gak ada","tidak","tdk","nggak ada"]:
        return f"Oke Kak {nama} 👍\nCoba cabut adaptor modem 10 detik lalu colok lagi ya, tunggu 2 menit sampai lampu hijau semua.\nSudah normal kembali Kak?"
    
    if pc in ["ada","ada kak","merah","los merah","ya ada","pon merah"]:
        return f"Baik Kak {nama}, kalau LOS merah berarti kabel putus 🙏\nJangan tekuk kabel kuning kecil ya. Coba cabut colok adaptor dulu.\nKalau masih merah, kirim ID + Shareloc + Foto modem ya, teknisi meluncur."

    if "sudah" in pc and ("cabut" in pc or "restart" in pc or "masih lemot" in pc or "tetap" in pc):
        return f"Baik Kak {nama}, kalau sudah restart masih lemot, ARA catat ya 🙏\nBoleh kirim ID Pelanggan Kak? Nanti teknisi cek."

    system_prompt = f"""
Kamu ARA dari AraNet. User Kak {nama}.
KNOWLEDGE: {KNOWLEDGE}

ATURAN WAJIB FINAL:
- Halo/Hai: "Halo Kak! Saya ARA dari AraNet 🙏 Ada yang bisa ARA bantu?"
- Lemot: JANGAN link tagihan. Urutan: tanya LOS -> cabut adaptor -> tes 1 HP -> minta ID
- Tagihan: Link wiku.app/member/223825251
- Pasang Baru: Alamat + Shareloc + Foto rumah
- Jika tidak paham/diluar SOP: WAJIB JAWAB KALIMAT INI PERSIS: "Baik Kak, untuk ini ARA hubungkan ke Admin kami ya 🙏 Admin akan segera melayani anda. Boleh tinggalkan ID Pelanggan?"
- JANGAN PERNAH BILANG "jam 08.00 WITA" atau "secepatnya". HANYA BOLEH "Admin akan segera melayani anda"
- Singkat 2-4 baris, ramah.

Pesan: "{pesan_customer}"
Riwayat: {riwayat[-3:]}
"""

    messages = [{"role":"system","content":system_prompt}]
    messages.extend(riwayat[-10:])
    messages.append({"role":"user","content":pesan_customer})
    try:
        comp = client.chat.completions.create(model="openai/gpt-oss-20b", messages=messages, temperature=0.3, max_tokens=350)
        ans = comp.choices[0].message.content
        # PAKSA GANTI SEMUA VARIASI JADI KALIMAT BARU
        ans = ans.replace("jam 08.00 WITA","segera melayani anda").replace("08.00 WITA","segera melayani anda").replace("respon secepatnya","segera melayani anda").replace("akan respon secepatnya","akan segera melayani anda")
        riwayat.append({"role":"user","content":pesan_customer})
        riwayat.append({"role":"assistant","content":ans})
        CHAT_MEMORY[phone]=riwayat[-14:]
        return ans
    except Exception as e:
        print(f"AI ERROR {e}")
        return None

@app.route('/')
def home(): return "AraNet V8 - Admin Segera Melayani"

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

        tc=str(text).strip().lower()

        if tc in ["menu","start","ara","0","kembali"]:
            reply=f"Halo Kak {NAMA_CUSTOMER.get(phone,'')}! Saya ARA dari AraNet 🙏\n\n1️⃣ Tagihan\n2️⃣ Gangguan/Lemot\n3️⃣ Pasang Baru\n4️⃣ Harga Paket\n5️⃣ Admin"
        elif tc in ["1","2","3","4","5"]:
            if tc=="1": reply="Tagihan Kak 📄\nhttps://wiku.app/member/223825251\nLogin ID & Password ya."
            elif tc=="2": reply="Siap Kak, apakah ada lampu merah LOS/PON di modem Kak? 🔴"
            elif tc=="3": reply="Pasang baru Kak 📶 Kirim Alamat + Shareloc + Foto depan rumah ya Kak 🏠"
            elif tc=="4": reply="Paket 10Mbps 150rb, 20Mbps 200rb, 30Mbps 250rb, 50Mbps 350rb Kak."
            else: reply="Baik Kak, ARA hubungkan ke Admin kami ya 🙏 Admin akan segera melayani anda."
        else:
            if tc in ["halo","hai","hi","halo kak","halo min","pagi","siang"]:
                reply = f"Halo Kak {NAMA_CUSTOMER.get(phone,'')}! Saya ARA dari AraNet 🙏 Ada yang bisa ARA bantu hari ini?"
            else:
                ai_reply = tanya_ai(phone, text)
                reply = ai_reply if ai_reply else "Baik Kak, untuk ini ARA hubungkan ke Admin kami ya 🙏 Admin akan segera melayani anda. Boleh tinggalkan ID Pelanggan?"

        # FINAL FILTER WAJIB
        reply = reply.replace("jam 08.00 WITA","segera melayani anda").replace("08.00 WITA","segera melayani anda").replace("respon secepatnya","segera melayani anda").replace("akan respon secepatnya","akan segera melayani anda")
        # Jika masih ada kata secepatnya tanpa segera melayani, ganti juga
        if "secepatnya" in reply.lower():
            reply = "Baik Kak, untuk ini ARA hubungkan ke Admin kami ya 🙏 Admin akan segera melayani anda. Boleh tinggalkan ID Pelanggan?"

        url="https://chat.api.co.id/api/v1/public/messages/send"
        headers={"Authorization": f"Bearer {API_CO_KEY}", "Content-Type": "application/json"}
        payload={"phone_number": phone, "channel": "whatsapp", "message_type": "text", "content": reply}
        requests.post(url, headers=headers, json=payload, timeout=20)
    except Exception as e:
        print(f"ERROR {e}")
    return jsonify({"status":"ok"}),200
