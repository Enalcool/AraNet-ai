from flask import Flask, request, jsonify
from groq import Groq
import os

app = Flask(__name__)
client = Groq(api_key=os.environ.get("GROQ_API_KEY"))

HTML = """
<!DOCTYPE html>
<html><head>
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
input{flex:1;padding:12px;border-radius:20px;border:none;outline:none}
button{padding:12px 18px;border-radius:20px;border:none;background:white;color:black;font-weight:bold}
</style>
</head><body>
<div class="top">🤖 AraNet-ai by Enalcool - LIVE</div>
<div id="box"><div class="bubble ai">Halo Marwah! Aku AraNet sudah jadi! Tanya apa aja dong.</div></div>
<div class="bottom">
<input id="inp" placeholder="Tanya sesuatu..." onkeydown="if(event.key==='Enter')kirim()">
<button onclick="kirim()">Kirim</button>
</div>
<script>
async function kirim(){
 let i=document.getElementById('inp'); let t=i.value.trim(); if(!t)return;
 let b=document.getElementById('box'); b.innerHTML+=`<div class='bubble me'>${t}</div>`; i.value=''; b.scrollTop=b.scrollHeight;
 let r=await fetch('/chat',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({message:t})});
 let j=await r.json(); b.innerHTML+=`<div class='bubble ai'>${j.reply}</div>`; b.scrollTop=b.scrollHeight;
}
</script>
</body></html>
"""

@app.route("/")
def home():
    return HTML

@app.route("/chat", methods=["POST"])
def chat():
    msg = request.json.get("message","")
    try:
        comp = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[
                {"role":"system","content":"Kamu adalah AraNet-ai, asisten cerdas buatan Enalcool dari Palopo. Jawab dengan ramah, bahasa Indonesia, singkat dan membantu."},
                {"role":"user","content":msg}
            ]
        )
        reply = comp.choices[0].message.content
    except Exception as e:
        reply = "Error: " + str(e) + " - Cek GROQ_API_KEY di Render Environment"
    return jsonify({"reply":reply})

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=10000)
