from flask import Flask, request, jsonify
from groq import Groq
import requests
import os
import re
import json
from datetime import datetime, timedelta
from difflib import get_close_matches

app = Flask(__name__)
GROQ_KEY = os.environ.get("GROQ_API_KEY","").strip()
client = Groq(api_key=GROQ_KEY) if GROQ_KEY else None
API_CO_KEY = os.environ.get("API_CO_ID_KEY","").strip()
TAVILY_KEY = os.environ.get("TAVILY_API_KEY","").strip()
VISION_MODEL = os.environ.get("VISION_MODEL","meta-llama/llama-4-scout-17b-16e-instruct").strip()

CHAT_MEMORY = {}
NAMA_CUSTOMER = {}
CHAT_STATE = {}
ADMIN_MODE = {}
LEARN_FILE = "wifi_learning.json"

WIFI_KEYWORDS = [
    "wifi","internet","lemot","lambat","lelet","buffering","lag","ping",
    "los","pon","merah","modem","router","sinyal","jaringan","konek","koneksi","tersambung",
    "password","sandi","ssid","nama wifi","paswot","paswod","pasword","paswor","passwor","huawei","5v5","hg8245","hg8145","zte","fiberhome","5g",
    "paket","mbps","kecepatan","promo","harga","pasang","daftar","langganan",
    "gangguan","putus","mati","tidak ada internet","hilang","rusak","error","lampu",
    "pindah","coverage","area","alamat","foto rumah","shareloc","teknisi","aranet","id pelanggan","foto","gambar"
]
BILLING_KEYWORDS = ["tagihan","bayar","wiku","bill","lunas","jatuh tempo","pembayaran"]
DISCLAIMER = "\n\n🤖 _ARA AI masih dalam proses belajar, jika ada yang kurang sesuai bisa langsung tanyakan ke Admin ya_ 🙏"

def is_admin_mode(phone):
    exp = ADMIN_MODE.get(phone)
    if not exp: return False
    if datetime.now() > exp:
        del ADMIN_MODE[phone]
        return False
    return True

def set_admin_mode(phone):
    besok = (datetime.now() + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    ADMIN_MODE[phone] = besok
    return besok

def is_admin_command(pesan):
    p = pesan.lower().strip()
    return p in ["admin","bicara admin","mau admin","ketik admin","panggil admin","admin kak","min admin"] or p.startswith("admin ")

def simpan_memory(phone, user_text, ai_text):
    try:
        riwayat = CHAT_MEMORY.get(phone, [])
        riwayat.append({"role":"user","content":user_text})
        riwayat.append({"role":"assistant","content":ai_text})
        CHAT_MEMORY[phone] = riwayat[-20:]
    except: pass

def cari_internet(query):
    if TAVILY_KEY:
        try:
            r = requests.post("https://api.tavily.com/search", json={
                "api_key": TAVILY_KEY, "query": query, "max_results": 3, "include_answer": True
            }, timeout=15)
            if r.status_code == 200:
                data = r.json()
                hasil = []
                if data.get("answer"): hasil.append(data["answer"])
                for x in data.get("results", [])[:3]:
                    if x.get("content"): hasil.append(x["content"][:600])
                if hasil: return "\n".join(hasil)[:2000]
        except Exception as e:
            print(f"TAVILY ERROR {e}")
    try:
        headers = {"User-Agent": "Mozilla/5.0"}
        r = requests.get("https://lite.duckduckgo.com/lite/", params={"q": query}, headers=headers, timeout=15)
        if r.status_code == 200:
            text = re.sub(r"<[^>]+>", " ", r.text)
            text = re.sub(r"\s+", " ", text)
            potongan = []
            for kata in ["lemot","lambat","wifi","router","modem","LOS","koneksi","internet"]:
                idx = text.lower().find(kata)
                if idx != -1:
                    potongan.append(text[max(0,idx-100):idx+400])
                if len(potongan) >= 3: break
            if potongan: return " ".join(potongan)[:2000]
            return text[:2000]
    except Exception as e:
        print(f"DDG ERROR {e}")
    return ""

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
    if "paswot" in p or "password" in p or "paswor" in p or "pasword" in p: return "GANTI_PASSWORD"
    if "los" in p or "merah" in p or "lampu" in p: return "LOS_MERAH"
    if "lemot" in p or "gangguan" in p or "koneksi" in p: return "GANGGUAN_LEMOT"
    return "WIFI_UMUM"

def is_wifi_related(pesan, phone=None):
    p=pesan.lower()
    if is_pasang_baru(p): return True
    if is_huawei_fuzzy(p) or is_non_huawei_fuzzy(p): return True
    if p.strip() in ["halo","hai","hi","halo kak","menu","1","2","3","4","5","admin","merah","pagi","siang","huawei","bukan huawei","huawai","huwai","bukan","merek lain","pasang wifi","mau pasang","tdk ada","tidak ada","ga ada","gak ada","tidak","tdk","nggak ada","ada merah","ada kak"]: return True
    if any(kw in p for kw in WIFI_KEYWORDS + BILLING_KEYWORDS): return True
    if phone and CHAT_MEMORY.get(phone): return True
    if CHAT_STATE.get(phone): return True
    return False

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

def get_tagihan_guide(nama):
    return f"Siap Kak {nama}, ini link tagihan AraNet ya 📄\nhttps://wiku.app/member/223825251\nLogin pakai ID Pelanggan & Password Kakak ya.\n\nKalau sudah bayar, abaikan pesan tagihan ya Kak 🙏\n\nMau bicara langsung sama Admin? Ketik *admin*{DISCLAIMER}"

def tanya_ai_gambar(phone, image_url, caption=""):
    nama = NAMA_CUSTOMER.get(phone,"")
    riwayat = CHAT_MEMORY.get(phone,[])
    caption_text = caption.strip() if caption else ""
    # Prompt khusus foto
    prompt_text = f"""
Kamu ARA AI AraNet. User Kak {nama}. Lihat gambar ini baik-baik.
Kalau ini foto MODEM:
- Sebutkan mereknya Huawei / ZTE / Fiberhome / tidak jelas
- Sebutkan lampu apa saja yang nyala, terutama LOS/PON merah atau hijau
- Kalau LOS merah: bilang kabel fiber putus/sinyal hilang, suruh cabut colok 10 detik, jangan tekuk kabel kuning, kirim ID + shareloc
- Kalau semua hijau tapi lemot: bilang coba cabut colok, jauhkan dari tembok, dll
Kalau ini foto RUMAH untuk pasang baru:
- Bilang sudah diterima, nanti teknisi cek coverage, minta alamat + shareloc + mau paket yang mana
Kalau ini SCREENSHOT error / struk / chat:
- Baca tulisannya, jelaskan artinya
Kalau tidak jelas: minta foto yang lebih dekat ke modemnya
Jawab santai 4-6 baris, pakai bahasa WA, jangan kaku.
Caption user: "{caption_text}"
Riwayat: {riwayat[-6:]}
"""
    # Coba model vision, kalau gagal fallback ke model lain
    model_coba = [VISION_MODEL, "meta-llama/llama-4-scout-17b-16e-instruct", "meta-llama/llama-3.2-11b-vision-preview"]
    last_err = None
    for model in model_coba:
        if not model: continue
        try:
            comp = client.chat.completions.create(
                model=model,
                messages=[{"role":"user","content":[
                    {"type":"text","text":prompt_text},
                    {"type":"image_url","image_url":{"url":image_url}}
                ]}],
                temperature=0.3, max_tokens=250
            )
            ans = comp.choices[0].message.content.strip()
            if ans and len(ans) > 20:
                if DISCLAIMER.strip() not in ans: ans = ans + DISCLAIMER
                simpan_memory(phone, caption_text if caption_text else "[Kirim foto modem]", ans)
                return ans
        except Exception as e:
            last_err = e
            print(f"VISION ERROR model {model}: {e}")
            continue
    # Fallback kalau vision tidak jalan: tetap balas, jangan diam
    fallback = f"Siap Kak {nama}, fotonya sudah ARA terima ya 📸\n\nBiar ARA bantu lebih tepat, itu foto modemnya lampu LOS-nya merah atau hijau Kak? Terus modemnya Huawei atau merek lain?\n\nKetik *Huawei* atau *Merek lain* ya, sama kirim ID Pelanggan Kakak 🙏{DISCLAIMER}"
    simpan_memory(phone, caption_text if caption_text else "[Kirim foto]", fallback)
    return fallback

def tanya_ai(phone, pesan_customer):
    if not client: return None
    nb=cari_nama(pesan_customer)
    if nb: NAMA_CUSTOMER[phone]=nb
    nama=NAMA_CUSTOMER.get(phone,"")
    riwayat=CHAT_MEMORY.get(phone,[])
    state = CHAT_STATE.get(phone, "")
    pc=pesan_customer.lower()
    original_text = pesan_customer.strip()

    def jawab(teks):
        simpan_memory(phone, pesan_customer, teks)
        return teks

    if is_wifi_related(pesan_customer, phone) and len(pesan_customer) > 5:
        save_learning(pesan_customer, get_kategori(pesan_customer))

    if is_pasang_baru(pc):
        CHAT_STATE[phone] = ""
        return jawab(get_pasang_baru_guide(nama))

    if is_billing_question(pesan_customer):
        CHAT_STATE[phone] = ""
        return jawab(get_tagihan_guide(nama))

    if state == "awaiting_modem_type":
        p_clean = pc.strip()
        if is_huawei_fuzzy(pc) and "bukan" not in pc and "merek lain" not in pc and "zte" not in pc and "fiberhome" not in pc:
            CHAT_STATE[phone] = ""
            typo_note = ""
            if "huawai" in pc or "huwawai" in pc or "huwai" in pc:
                typo_note = f'(Maksud Kak "{original_text}" itu *Huawei* ya 😉)\n\n'
            return jawab(get_huawei_guide(nama, typo_note))
        if "merek lain" in pc or "merk lain" in pc or "zte" in pc or "fiberhome" in pc or "selain" in pc or p_clean in ["merek lain","merk lain","lain","lainnya","zte","fiberhome"]:
            CHAT_STATE[phone] = ""
            typo_note = ""
            if "merek lain" in pc or "merk lain" in pc:
                typo_note = f'(Oke Kak, "{original_text}" berarti *selain Huawei* ya 😉)\n\n'
            return jawab(get_non_huawei_guide(nama, typo_note))
        return jawab(f"""Siap Kak {nama}, biar tidak keliru jawabnya *Huawei* atau *Merek lain* ya 🙏

Ketik salah satu saja Kak:
- *Huawei*
- *Merek lain*{DISCLAIMER}""")

    if is_non_huawei_fuzzy(pc):
        if any(k in pc for k in ["paswot","password","paswor","pasword","caranya","cara","gimana","bagaimana","ganti"]):
            typo_note = ""
            if re.search(r"buka\s+hu?a?w?a?i?", pc):
                typo_note = f'(Oke Kak, "{original_text}" maksudnya *bukan Huawei* ya Kak? 😉)\n\n'
            CHAT_STATE[phone] = ""
            return jawab(get_non_huawei_guide(nama, typo_note))

    if "lampu merah" in pc or "los merah" in pc or "pon merah" in pc or ("merah" in pc and ("menyala" in pc or "lampu" in pc or "modem" in pc or "koneksi" in pc)):
        CHAT_STATE[phone] = ""
        return jawab(f"Baik Kak {nama}, kalau Wifi tidak ada koneksi & ada lampu merah LOS menyala itu berarti kabel fiber putus / sinyal hilang Kak 🙏\n\n1. Jangan tekuk kabel kuning kecil\n2. Cabut adaptor modem 10 detik, colok lagi, tunggu 2 menit\n3. Kalau masih merah, kirim ID Pelanggan + Foto modem + Shareloc ya, teknisi cek segera.{DISCLAIMER}")

    if "paswot" in pc or "password" in pc or "pasword" in pc or "paswor" in pc or "passwor" in pc or "ganti sandi" in pc or "ganti nama wifi" in pc or "ganti pw" in pc or "ganti pas" in pc or ("ganti" in pc and ("wifi" in pc or "pas" in pc or "sandi" in pc or "password" in pc or "paswor" in pc)) or ("cara" in pc and "ganti" in pc):
        if is_huawei_fuzzy(pc):
            typo_note = ""
            if "huawai" in pc or "huwawai" in pc: typo_note = f'(Maksud Kak "{original_text}" itu *Huawei* ya Kak? 😉)\n\n'
            CHAT_STATE[phone] = ""
            return jawab(get_huawei_guide(nama, typo_note))
        if is_non_huawei_fuzzy(pc) and ("merek lain" in pc or "zte" in pc or "fiberhome" in pc or "selain" in pc):
            typo_note = ""
            if "buka" in pc: typo_note = f'(Oke Kak, "{original_text}" maksudnya *bukan Huawei* ya 😉)\n\n'
            CHAT_STATE[phone] = ""
            return jawab(get_non_huawei_guide(nama, typo_note))
        CHAT_STATE[phone] = "awaiting_modem_type"
        return jawab(f"""Siap Kak {nama}, mau ganti password wifi ya 📶

Boleh tau modemnya apa Kak?

Jawab aja santai:
- *Huawei* -> Kalo modemnya Huawei (HG8145V5 / HG8245)
- *Merek lain* -> Kalo modemnya ZTE / Fiberhome / merek lain

Ketik *Huawei* atau *Merek lain* ya Kak, biar ARA jelasin sesuai modemnya 🙏{DISCLAIMER}""")

    if is_huawei_fuzzy(pc) and len(pc) < 20:
        typo_note = ""
        if pc.strip() != "huawei": typo_note = f'(Maksud Kak "{original_text}" itu *Huawei* ya Kak? 😉)\n\n'
        CHAT_STATE[phone] = ""
        return jawab(get_huawei_guide(nama, typo_note))

    if is_non_huawei_fuzzy(pc) and len(pc) < 25:
        typo_note = ""
        if "buka" in pc or "merek lain" in pc: typo_note = f'(Oke Kak, "{original_text}" itu *selain Huawei* ya 😉)\n\n'
        CHAT_STATE[phone] = ""
        last_msgs = " ".join([m.get("content","").lower() for m in riwayat[-6:]])
        if "password" in last_msgs or "paswot" in last_msgs or "paswor" in last_msgs or "modem" in last_msgs:
            return jawab(get_non_huawei_guide(nama, typo_note))
        else:
            CHAT_STATE[phone] = "awaiting_modem_type"
            return jawab(f"""Oke Kak {nama}, modemnya *bukan Huawei / merek lain* ya? 😉

Mau ganti password wifi kah Kak? Ketik *Huawei* kalau Huawei, ketik *Merek lain* kalau ZTE / Fiberhome ya Kak 🙏{DISCLAIMER}""")

    if "pasang" in pc or "daftar" in pc or "pendaftaran" in pc:
        CHAT_STATE[phone] = ""
        return jawab(get_pasang_baru_guide(nama))

    query_web = pesan_customer
    if "lemot" in pc or "lambat" in pc or "lelet" in pc:
        query_web = "wifi lemot penyebab dan cara mengatasi router modem"
    hasil_web = cari_internet(query_web)
    print(f"WEB SEARCH [{query_web}] -> {hasil_web[:200] if hasil_web else 'KOSONG'}")

    system_prompt=f"""
Kamu ARA AI dari AraNet. User Kak {nama}. Bahasa santai, tidak kaku, seperti admin WA beneran.
Kamu HARUS baca riwayat dan JANGAN tanya ulang yang sudah ditanya.
JANGAN jawab muter-muter "bisa dijelaskan kendala?" kalau user sudah bilang lemot. Jelaskan langsung.
Aturan lemot:
- Kalau user bilang lemot: JELASKAN penyebabnya + tanya ada lampu merah LOS tidak.
- Kalau di riwayat kamu sudah tanya lampu merah dan user jawab "tdk ada": LANGSUNG lanjut suruh cabut adaptor 10 detik, colok lagi, tunggu 2 menit. Jangan tanya lampu merah lagi.
- Kalau user jawab "ada merah": suruh jangan tekuk kabel kuning, cabut colok, kalau masih merah kirim ID + foto + shareloc.
- Kalau user jawab pendek "ya/tidak/oke/tdk ada": lihat riwayat, jawab sesuai itu.
HARAM SEBUT tagihan/wiku/link/bayar jika bukan soal tagihan.
HARAM SEBUT modem router umum jika soal pasang baru.
Jawab 4-6 baris, jelas, nyambung.
Hasil cari internet (rangkum, jangan copy mentah):
{hasil_web if hasil_web else "Tidak ada hasil web, jawab pakai pengetahuanmu tapi tetap jelaskan."}
Riwayat terakhir: {riwayat[-10:]}
Pesan terakhir user: "{pesan_customer}"
"""
    messages=[{"role":"system","content":system_prompt}]
    messages.extend(riwayat[-10:])
    messages.append({"role":"user","content":pesan_customer})
    try:
        comp=client.chat.completions.create(model="openai/gpt-oss-20b", messages=messages, temperature=0.4, max_tokens=250)
        ans=comp.choices[0].message.content.strip()
        if len(ans) < 30:
            ans = f"Baik Kak {nama}, wifi lemot itu biasanya karena jauh dari modem, banyak perangkat, atau ada gangguan sinyal Kak.\n\nCoba dulu cabut adaptor modem 10 detik, colok lagi tunggu 2 menit ya. Ada lampu merah LOS di modem tidak Kak?{DISCLAIMER}"
        if "wiku" in ans.lower() and not is_billing_question(pesan_customer): ans=f"Baik Kak {nama}, untuk jaringan gangguan, bisa infokan alamatnya Kak? Ada LOS merah di modem? Coba cabut adaptor 10 detik dulu ya 🙏"
        if ("modem dan router" in ans.lower() and "pasang" in pc) or ("rp 50.000" in ans.lower() and "pasang" in pc):
            return jawab(get_pasang_baru_guide(nama))
        if DISCLAIMER.strip() not in ans: ans = ans + DISCLAIMER
        simpan_memory(phone, pesan_customer, ans)
        return ans
    except Exception as e:
        print(f"AI ERROR {e}")
        if is_pasang_baru(pc):
            return jawab(get_pasang_baru_guide(nama))
        return jawab(f"Baik Kak {nama}, wifi lemot bisa karena jauh dari modem atau ada gangguan Kak. Coba cabut adaptor 10 detik ya, ada lampu merah tidak? Kalau masih lemot kirim ID + foto modem ya{DISCLAIMER}")

@app.route('/')
def home(): return f"AraNet V29 Vision+Internet - Admin {len(ADMIN_MODE)} nomor - {len(load_learning())} belajar"
@app.route('/learning')
def lihat_belajar(): return jsonify({"total": len(load_learning()), "data": load_learning()[-20:]})
@app.route('/admin-mode')
def lihat_admin(): return jsonify({"total": len(ADMIN_MODE), "data": {k: str(v) for k,v in ADMIN_MODE.items()}})
@app.route('/webhook', methods=['GET','POST'])
def webhook():
    if request.method=='GET': return request.args.get('hub.challenge') or "ok", 200
    try:
        data=request.get_json(force=True)
        phone=text=None
        image_url=None
        caption=""
        if isinstance(data, dict) and 'data' in data:
            d=data['data']
            phone=d.get('customer_phone') or d.get('from')
            # caption / teks
            txt_obj=d.get('text')
            if isinstance(txt_obj, dict):
                text=txt_obj.get('body') or txt_obj.get('caption') or ""
                # kadang link gambar ada di dalam text object
                if not image_url:
                    image_url = txt_obj.get('link') or txt_obj.get('url') or txt_obj.get('image_url') or txt_obj.get('media_url')
            else:
                text=d.get('content') or txt_obj
            caption = d.get('caption') or (text if isinstance(text,str) else "") or ""
            # cari link gambar di banyak tempat (format API.CO.ID beda-beda)
            if not image_url:
                image_url = d.get('image_url') or d.get('media_url') or d.get('image') or d.get('photo') or d.get('url') or d.get('link')
            if not image_url and isinstance(d.get('media'), dict):
                m=d['media']
                image_url = m.get('url') or m.get('link') or m.get('image_url')
            if not image_url and isinstance(d.get('document'), dict):
                m=d['document']
                image_url = m.get('url') or m.get('link')
            # tipe pesan
            msg_type = str(d.get('type') or d.get('message_type') or "").lower()
            if msg_type in ["image","photo","picture"] and not image_url:
                # tetap coba cari di seluruh payload string url
                for v in d.values():
                    if isinstance(v,str) and v.startswith("http") and ("jpg" in v or "png" in v or "jpeg" in v):
                        image_url=v; break
            # kalau text itu link gambar
            if isinstance(text,str) and text.startswith("http") and ("jpg" in text or "png" in text):
                image_url=text; text=""
            print(f"IN: phone={phone} type={msg_type} text={text} image={image_url} caption={caption} raw={str(d)[:500]}")
        if not phone: return jsonify({"status":"ok"}),200
        if not text and not image_url: return jsonify({"status":"ok"}),200
        if text and "wiku.app/member" in str(text) and "Halo Kak" in str(text): return jsonify({"status":"skip"}),200

        tc=str(text).strip() if text else ""
        tc_low=tc.lower()

        # --- MODE ADMIN ---
        if tc_low in ["lanjut ai","lanjut","ai lagi","balas ai"]:
            if phone in ADMIN_MODE: del ADMIN_MODE[phone]
            CHAT_STATE[phone] = ""
            reply=f"Oke Kak {NAMA_CUSTOMER.get(phone,'')}, ARA lanjut balas lagi ya 🙏 Ada yang bisa ARA bantu?{DISCLAIMER}"
            simpan_memory(phone, tc, reply)
            url="https://chat.api.co.id/api/v1/public/messages/send"
            headers={"Authorization": f"Bearer {API_CO_KEY}", "Content-Type": "application/json"}
            payload={"phone_number": phone, "channel": "whatsapp", "message_type": "text", "content": reply}
            requests.post(url, headers=headers, json=payload, timeout=20)
            return jsonify({"status":"ok"}),200

        if is_admin_command(tc):
            sampai=set_admin_mode(phone)
            CHAT_STATE[phone] = ""
            reply=f"Oke Kak {NAMA_CUSTOMER.get(phone,'')} 👍\n\nMulai sekarang Kakak bicara langsung dengan *Admin AraNet* ya.\nARA tidak akan balas chat Kakak lagi sampai jam *00.00* malam ini.\nBesok ARA balas lagi otomatis.\n\nSilakan lanjut chat sama Admin ya Kak 🙏"
            url="https://chat.api.co.id/api/v1/public/messages/send"
            headers={"Authorization": f"Bearer {API_CO_KEY}", "Content-Type": "application/json"}
            payload={"phone_number": phone, "channel": "whatsapp", "message_type": "text", "content": reply}
            requests.post(url, headers=headers, json=payload, timeout=20)
            print(f"ADMIN MODE ON: {phone} sampai {sampai}")
            return jsonify({"status":"ok"}),200

        if is_admin_mode(phone):
            print(f"ADMIN MODE -> AI DIAM: {phone} | {tc} | {image_url}")
            return jsonify({"status":"admin_mode"}),200

        # --- V29: KALAU ADA GAMBAR, LANGSUNG KE VISION ---
        if image_url:
            reply=tanya_ai_gambar(phone, image_url, caption or tc)
        elif not is_wifi_related(tc, phone):
            print(f"BUKAN WIFI -> DIAM: {tc}")
            return jsonify({"status":"ignored"}),200
        elif tc_low in ["menu","start","ara","0","kembali"]:
            CHAT_STATE[phone] = ""
            reply=f"Halo Kak {NAMA_CUSTOMER.get(phone,'')}! Saya ARA AI dari AraNet 🙏\n\n1️⃣ Tagihan\n2️⃣ Gangguan/Lemot\n3️⃣ Pasang Baru\n4️⃣ Harga Paket\n5️⃣ Bicara dengan Admin\n\nKetik angka / ketik *admin* kalau mau bicara langsung sama Admin ya{DISCLAIMER}"
            simpan_memory(phone, tc, reply)
        elif tc_low in ["1","2","3","4","5"]:
            if tc_low=="1": 
                CHAT_STATE[phone] = ""
                reply=get_tagihan_guide(NAMA_CUSTOMER.get(phone,""))
            elif tc_low=="2": 
                CHAT_STATE[phone] = "awaiting_los_answer"
                reply=f"Siap Kak, apakah ada lampu merah LOS/PON di modem Kak? 🔴\nKetik *tdk ada* kalau tidak ada, *ada merah* kalau ada ya{DISCLAIMER}"
            elif tc_low=="3": 
                reply=get_pasang_baru_guide(NAMA_CUSTOMER.get(phone,""))
            elif tc_low=="4":
                reply=get_pasang_baru_guide(NAMA_CUSTOMER.get(phone,""))
            elif tc_low=="5":
                sampai=set_admin_mode(phone)
                reply=f"Oke Kak {NAMA_CUSTOMER.get(phone,'')} 👍\n\nMulai sekarang Kakak bicara langsung dengan *Admin AraNet* ya.\nARA tidak akan balas lagi sampai jam *00.00* malam ini.\n\nSilakan lanjut chat sama Admin ya Kak 🙏"
                print(f"ADMIN MODE ON via menu 5: {phone} sampai {sampai}")
            if tc_low!="5":
                simpan_memory(phone, tc, reply)
        else:
            if tc_low in ["halo","hai","hi","halo kak","halo min"]:
                reply=f"Halo Kak {NAMA_CUSTOMER.get(phone,'')}! Saya ARA AI dari AraNet 🙏 Ada yang bisa ARA bantu hari ini?\n\nKetik *menu* buat pilihan, atau ketik *admin* kalau mau bicara langsung sama Admin.{DISCLAIMER}"
                simpan_memory(phone, tc, reply)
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
