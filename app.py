import os, re, time, requests, json
from flask import Flask, request, jsonify

app = Flask(__name__)

GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "GANTI_DENGAN_API_KEY_KAKAK")
APICO_TOKEN = os.environ.get("APICO_TOKEN", "GANTI_DENGAN_TOKEN_APICO")
APICO_URL = "https://chat.api.co.id/api/v1/public/send-message"

PAUSED = {}
ADMIN_LAST_REPLY = {}
BOT_SENT = {}

DISCLAIMER = "\n\nSaya ARA AI dan masih dalam proses belajar, jika ada kesalahan informasi mohon maaf dan akan diteruskan ke admin kami."

INFO_HUAWEI = "Huawei: Harga ... (isi data lama Kakak)"
INFO_ZTE = "ZTE: Harga ... (isi data lama Kakak)"
INFO_PASANG = "Pasang Baru: Syarat KTP, biaya ... (isi data lama Kakak)"

def kirim_wa(phone, pesan):
    try:
        BOT_SENT[phone] = time.time()
        payload = {"phone": phone, "message": pesan, "type": "text"}
        headers = {"Authorization": f"Bearer {APICO_TOKEN}", "Content-Type": "application/json"}
        r = requests.post(APICO_URL, json=payload, headers=headers, timeout=20)
        print(f"KIRIM KE {phone}: {r.status_code} {r.text[:200]}")
        return r
    except Exception as e:
        print(f"GAGAL KIRIM: {e}")
        return None

def tanya_ai(pesan_user):
    try:
        headers = {"Authorization": f"Bearer {GROQ_API_KEY}", "Content-Type": "application/json"}
        payload = {
            "model": "llama-3.1-8b-instant",
            "messages": [
                {"role": "system", "content": "Kamu ARA AI, CS AraNet Palopo. Jawab ramah, singkat, bahasa Indonesia santai. Jika ditanya harga Huawei, ZTE, pasang baru, jawab sesuai data. Jika tidak tahu, bilang akan diteruskan ke admin."},
                {"role": "user", "content": pesan_user}
            ],
            "temperature": 0.7,
            "max_tokens": 500
        }
        r = requests.post("https://api.groq.com/openai/v1/chat/completions", json=payload, headers=headers, timeout=30)
        data = r.json()
        return data['choices'][0]['message']['content']
    except Exception as e:
        print(f"GROQ ERROR: {e}")
        return "Maaf, sistem sedang sibuk, akan diteruskan ke admin kami."

@app.route('/webhook', methods=['GET','POST'])
def webhook():
    if request.method == 'GET':
        return request.args.get('hub.challenge') or "ok", 200
    try:
        data = request.get_json(force=True)
        print(f"WEBHOOK MASUK: {data}")

        # ===== ANTI-LOOP V23.8 - SUDAH DIPERBAIKI, TIDAK SENSITIF LAGI =====
        evt = ""
        if isinstance(data, dict):
            evt = str(data.get('event','') or data.get('type','') or data.get('event_type','')).lower().strip()
        raw = str(data).lower()
        # Hanya anggap Sent kalau event-nya PERSIS message_sent, bukan karena ada kata sent_at
        is_sent_event = evt in ["message_sent", "message sent", "sent", "outgoing", "message-sent"]

        if is_sent_event:
            phone_tmp = None
            try:
                d_tmp = data.get('data', {}) if isinstance(data, dict) else {}
                if not isinstance(d_tmp, dict):
                    d_tmp = data
                phone_tmp = d_tmp.get('customer_phone') or d_tmp.get('to') or d_tmp.get('phone_number') or d_tmp.get('to_number') or d_tmp.get('from') or d_tmp.get('phone')
            except: pass

            if phone_tmp and phone_tmp in BOT_SENT and (time.time() - BOT_SENT[phone_tmp] < 30):
                print(f"ANTI-LOOP: Pesan Bot sendiri ke {phone_tmp}, DIABAIKAN")
                return jsonify({"status":"ignore_own_bot_msg"}),200
            if "ara ai masih dalam proses belajar" in raw or "saya ara ai" in raw:
                print("ANTI-LOOP: Pesan Bot sendiri, DIABAIKAN")
                return jsonify({"status":"ignore_own_bot_msg"}),200
            if phone_tmp:
                PAUSED[phone_tmp] = True
                ADMIN_LAST_REPLY[phone_tmp] = time.time()
                print(f"AUTO-PAUSE: Admin balas -> PAUSED {phone_tmp}")
            return jsonify({"status":"paused_admin_reply"}),200
        # ===== END ANTI-LOOP =====

        # ===== AMBIL PHONE & TEXT - BISA BACA SEMUA BENTUK API.CO.ID =====
        phone = text = None
        d = {}
        if isinstance(data, dict):
            if 'data' in data and isinstance(data['data'], dict):
                d = data['data']
            else:
                d = data
            phone = d.get('customer_phone') or d.get('from') or d.get('sender') or d.get('phone') or d.get('to') or d.get('customerPhone') or d.get('from_number')
            if not phone and 'message' in d and isinstance(d['message'], dict):
                phone = d['message'].get('from') or d['message'].get('phone') or d['message'].get('sender')
            txt_obj = d.get('text') or d.get('message') or d.get('content') or d.get('body') or d.get('caption')
            if isinstance(txt_obj, dict):
                text = txt_obj.get('body') or txt_obj.get('text') or txt_obj.get('content') or txt_obj.get('message')
            else:
                text = txt_obj
            is_from_me = d.get('is_from_me') or d.get('from_me') or d.get('is_from_admin')
            if is_from_me:
                if phone:
                    PAUSED[phone] = True
                    ADMIN_LAST_REPLY[phone] = time.time()
                return jsonify({"status":"paused_admin_reply"}),200

        if not phone or not text:
            print(f"GAGAL BACA PESAN: phone={phone} text={text} data={data}")
            return jsonify({"status":"ok"}),200

        text = str(text).strip()
        text_lower = text.lower()
        print(f"PESAN DARI {phone}: {text}")

        if text_lower.startswith("#ambil"):
            parts = text.split()
            target = parts[1] if len(parts) > 1 else phone
            PAUSED[target] = True
            ADMIN_LAST_REPLY[target] = time.time()
            kirim_wa(phone, "Siap, Bot DIAM untuk pelanggan itu. Admin lanjut manual.")
            return jsonify({"status":"manual_pause"}),200
        if text_lower.startswith("#bot"):
            parts = text.split()
            target = parts[1] if len(parts) > 1 else phone
            PAUSED.pop(target, None)
            ADMIN_LAST_REPLY.pop(target, None)
            kirim_wa(phone, "Siap, Bot AKTIF lagi untuk pelanggan itu.")
            return jsonify({"status":"manual_resume"}),200

        if phone in ADMIN_LAST_REPLY:
            selisih = time.time() - ADMIN_LAST_REPLY[phone]
            if selisih < 1800:
                print(f"AUTO-PAUSE: Admin baru balas {int(selisih/60)} menit lalu, Bot DIAM untuk {phone}")
                return jsonify({"status":"auto_paused"}),200
            else:
                PAUSED.pop(phone, None)
                ADMIN_LAST_REPLY.pop(phone, None)

        if phone in PAUSED:
            print(f"PAUSED: {phone} masih dipegang Admin, Bot DIAM")
            return jsonify({"status":"paused"}),200

        jawaban = ""
        if "huawei" in text_lower:
            jawaban = INFO_HUAWEI
        elif "zte" in text_lower:
            jawaban = INFO_ZTE
        elif "pasang baru" in text_lower or "pasang" in text_lower:
            jawaban = INFO_PASANG
        else:
            jawaban = tanya_ai(text)

        if "ARA AI" not in jawaban:
            jawaban = jawaban + DISCLAIMER

        kirim_wa(phone, jawaban)
        return jsonify({"status":"replied"}),200

    except Exception as e:
        print(f"WEBHOOK ERROR: {e}")
        return jsonify({"status":"error", "msg": str(e)}),200

@app.route('/')
def home():
    return "AraNet AI V23.8 ANTI-LOOP AKTIF", 200

if __name__ == '__main__':
    port = int(os.environ.get("PORT", 5000))
    app.run(host='0.0.0.0', port=port)
