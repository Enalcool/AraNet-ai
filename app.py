from flask import Flask, request, jsonify
from groq import Groq
import requests
import os

app = Flask(__name__)
client = Groq(api_key=os.environ.get("GROQ_API_KEY"))

# --- CONFIG WA ---
VERIFY_TOKEN = "aranet123"
WIKU_WEBHOOK = "https://api.wiku.app/wa/webhook"
WHATSAPP_TOKEN = os.environ.get("WHATSAPP_TOKEN")
PHONE_NUMBER_ID = os.environ.get("PHONE_NUMBER_ID")

HTML = """
<!DOCTYPE html><html><head>
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>AraNet AI</title>
<style>
body{margin:0;font-family:Arial;background:#111;color:white;display:flex;flex-direction:column;height:100vh}
.top{padding:15px;text-align:center;background:black;border-bottom:1px solid #333;font-weight:bold}
#box{flex:1;overflow-y:auto;padding:15px;display:flex;flex-direction:column;gap:10px}
.bubble{padding:10px 15px;border-radius:15px;max-width:80%;line-height:1.4}
.me{background:#0b93f6;align-self:flex-end}
.ai{background:#262626;align-self:flex-start}
.bottom{display:flex;padding:10px;background:#000;gap:10px}
input{flex:1;padding:12px;border-radius:20px;border:none;background:#222;color:white}
button{padding:12px 18px;border-radius:20px;border:none;background:#0b93f6;color:white;font-weight:bold}
</style></head><body>
<div class="top">AraNet AI - by Enalcool</div>
<div id="box"><div class="bubble ai">Halo Marwah! Aku AraNet sudah jadi! Tanya apa aja, atau hubungkan ke WA.</div></div>
<div class="bottom"><input id="inp" placeholder="Ketik pesan..."><button onclick="send()">Kirim</button></div>
<script>
async function send(){
 let i=document.getElementById('inp'); let t=i.value; if(!t)return;
 let b=document.getElementById('box');
 b.innerHTML+=`<div class="bubble me">${t}</div>`; i.value='';
 let r=await fetch('/chat',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({message:t})});
 let d=await r.json();
 b.innerHTML+=`<div class="bubble ai">${d.reply}</div>`; b.scrollTop=b.scrollHeight;
}
</script></body></html>
"""

def tanya_aranet(pesan):
    try:
        chat = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[
                {"role":"system","content":"Kamu adalah AraNet AI, asisten CS untuk ISP / RT/RW Net bernama Enalcool di Palopo. Jawab ramah, singkat, bahasa Indonesia. Kalau ada yang tanya tagihan, minta ID pelanggan atau nomor WA."},
                {"role":"user","content": pesan}
            ]
        )
        return chat.choices[0].message.content
    except Exception as e:
        return f"Maaf ada gangguan AI: {e}"

@app.route("/")
def home():
    return HTML

@app.route("/chat", methods=["POST"])
def chat():
    msg = request.json.get("message","")
    return jsonify({"reply": tanya_aranet(msg)})

# --- WEBHOOK WA UNTUK WIKU + AI ---
@app.route("/webhook", methods=["GET","POST"])
def webhook():
    if request.method == "GET":
        if request.args.get("hub.verify_token") == VERIFY_TOKEN:
            return request.args.get("hub.challenge")
        return "Token salah", 403

    data = request.get_json()
    # 1. Teruskan ke Wiku dulu biar billing tetap jalan
    try:
        requests.post(WIKU_WEBHOOK, json=data, timeout=5)
    except:
        pass

    # 2. Jawab pakai AI kalau bukan keyword billing
    try:
        value = data['entry'][0]['changes'][0]['value']
        if 'messages' in value:
            msg_obj = value['messages'][0]
            from_number = msg_obj['from']
            text = msg_obj['text']['body'].lower()

            # Kalau keyword billing, biar Wiku yang jawab, kita skip
            billing_keywords = ["cek tagihan", "tagihan", "invoice", "bayar", "info"]
            if any(k in text for k in billing_keywords):
                return "OK", 200

            balasan = tanya_aranet(msg_obj['text']['body'])
            # Kirim balik ke WA
            url = f"https://graph.facebook.com/v19.0/{PHONE_NUMBER_ID}/messages"
            headers = {"Authorization": f"Bearer {WHATSAPP_TOKEN}", "Content-Type": "application/json"}
            body = {"messaging_product":"whatsapp","to":from_number,"type":"text","text":{"body":balasan}}
            requests.post(url, json=body, headers=headers)
    except Exception as e:
        print(e)
    return "OK", 200

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=10000)
