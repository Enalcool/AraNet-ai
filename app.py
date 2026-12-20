from flask import Flask, request, jsonify
from groq import Groq
import requests, os, re, json, base64
from datetime import datetime, timedelta
from difflib import get_close_matches
app = Flask(__name__)
GROQ_KEY=os.environ.get("GROQ_API_KEY","").strip()
client=Groq(api_key=GROQ_KEY) if GROQ_KEY else None
API_CO_KEY=os.environ.get("API_CO_ID_KEY","").strip()
TAVILY_KEY=os.environ.get("TAVILY_API_KEY","").strip()
VISION_MODEL=os.environ.get("VISION_MODEL","meta-llama/llama-3.2-11b-vision-preview").strip()
CHAT_MEMORY={};NAMA_CUSTOMER={};CHAT_STATE={};ADMIN_MODE={}
LEARN_FILE="wifi_learning.json"
WIFI=["wifi","internet","lemot","lambat","lelet","buffering","lag","ping","los","pon","merah","modem","router","sinyal","jaringan","konek","koneksi","password","sandi","ssid","paswot","paswod","pasword","paswor","passwor","huawei","hg8245","hg8145","zte","fiberhome","5g","5v5","paket","mbps","promo","harga","pasang","daftar","langganan","gangguan","putus","mati","error","lampu","coverage","area","teknisi","aranet","id pelanggan","foto","antena","samping","parekaju","tampa","tercover","pindah","pemindahan","bobol","dibobol","curi","dicuri","jebol","scan","barcode","qr","numapang","tetangga"]
BILL=["tagihan","bayar","wiku","bill","lunas","jatuh tempo","pembayaran"]
DISCLAIMER="\n\n🤖 _ARA AI masih dalam proses belajar, jika ada yang kurang sesuai bisa langsung tanyakan ke Admin ya_ 🙏"
def is_admin_mode(p):
    e=ADMIN_MODE.get(p)
    if not e:return False
    if datetime.now()>e:del ADMIN_MODE[p];return False
    return True
def set_admin_mode(p):
    b=(datetime.now()+timedelta(days=1)).replace(hour=0,minute=0,second=0,microsecond=0);ADMIN_MODE[p]=b;return b
def is_admin_command(m):
    p=m.lower().strip();return p in ["admin","bicara admin","mau admin","ketik admin","panggil admin","admin kak","min admin"] or p.startswith("admin ")
def simpan(p,u,a):
    try:
        r=CHAT_MEMORY.get(p,[]);r.append({"role":"user","content":u});r.append({"role":"assistant","content":a});CHAT_MEMORY[p]=r[-20:]
    except:pass
def cari_internet(q):
    print(f"GOOGLE CARI: {q} TAVILY={'ADA' if TAVILY_KEY else 'KOSONG'}")
    if TAVILY_KEY:
        try:
            r=requests.post("https://api.tavily.com/search",json={"api_key":TAVILY_KEY,"query":q,"max_results":3,"include_answer":True},timeout=10)
            print(f"TAVILY STATUS {r.status_code}")
            if r.status_code==200:
                d=r.json();h=[]
                if d.get("answer"):h.append(d["answer"])
                for x in d.get("results",[])[:3]:
                    if x.get("content"):h.append(x["content"][:600])
                if h:
                    hasil="\n".join(h)[:2500];print(f"GOOGLE OK TAVILY {len(hasil)}");return hasil
        except Exception as e:print(f"TAVILY ERROR {e}")
    try:
        r=requests.get("https://lite.duckduckgo.com/lite/",params={"q":q},headers={"User-Agent":"Mozilla/5.0"},timeout=10)
        print(f"DDG STATUS {r.status_code} LEN {len(r.text)}")
        if r.status_code==200 and len(r.text)>1000:
            t=re.sub(r"\s+"," ",re.sub(r"<[^>]+>"," ",r.text))
            if len(t)>300:print(f"GOOGLE OK DDG {t[:150]}");return t[:2500]
    except Exception as e:print(f"DDG ERROR {e}")
    print("GOOGLE KOSONG");return ""
def is_huawei(pesan):
    p=pesan.lower()
    if re.search(r"(bukan|buka)\s+hu?a?wa?i?",p):return False
    if "5v5" in p or "hg8145" in p:return True
    for t in ["huawei","huawai","huwai","hauwei","huwaei","hawuei","huawe","huwawai"]:
        if t in p and "bukan" not in p:return True
    for w in re.findall(r"[a-z0-9]+",p):
        if len(w)>=4 and get_close_matches(w,["huawei"],n=1,cutoff=0.75) and "bukan" not in p:return True
    return False
def is_non_huawei(pesan):
    p=pesan.lower()
    if re.search(r"(bukan|buka)\s+hu?a?w?a?i?",p):return True
    if "merek lain" in p or "merk lain" in p or "selain huawei" in p or "zte" in p or "fiberhome" in p:return True
    if p.strip() in ["bukan","tidak","tdk","ga","gak","no","buka","merek lain","merk lain","lain","lainnya","bukan huawei"]:return True
    return False
def is_tdk_tau(p):
    return any(k in p for k in ["tdk tau","tidak tau","tak tau","ga tau","gak tau","nggak tau","ndak tau","tdk tahu","tidak tahu","gak tahu","nggak tahu","kurang tau","kurang tahu","bingung"])
def is_pasang(pesan):
    p=pesan.lower();return any(k in p for k in ["pasang wifi","pasang baru","mau pasang","ingin pasang","daftar wifi","pasang dirumah","pasang di rumah","pendaftaran","biaya pasang","berapa biaya","biaya perbulan","biaya bulanan","harga pasang"])
def load_learning():
    try:
        if os.path.exists(LEARN_FILE):
            with open(LEARN_FILE,"r",encoding="utf-8") as f:return json.load(f)
    except:pass
    return []
def save_learning(pesan,kat):
    try:
        d=load_learning()
        if any(x["pesan"].lower()==pesan.lower() for x in d[-50:]):return
        d.append({"tanggal":datetime.now().strftime("%Y-%m-%d %H:%M"),"pesan":pesan,"kategori":kat});d=d[-200:]
        with open(LEARN_FILE,"w",encoding="utf-8") as f:json.dump(d,f,ensure_ascii=False,indent=2)
    except:pass
def get_kat(pesan):
    p=pesan.lower()
    if "scan" in p or "barcode" in p or "qr" in p:return "SCAN_BARCODE"
    if "bobol" in p or "dicuri" in p or "jebol" in p:return "DIBOBOL"
    if "pindah" in p:return "PINDAH_ALAMAT"
    if is_pasang(p):return "PASANG_BARU"
    if any(k in p for k in BILL):return "TAGIHAN"
    if "paswot" in p or "password" in p or "paswor" in p:return "GANTI_PASSWORD"
    if "los" in p or "merah" in p:return "LOS_MERAH"
    if "lemot" in p or "gangguan" in p:return "GANGGUAN"
    return "WIFI_UMUM"
def is_wifi(pesan,phone=None):
    p=pesan.lower()
    if is_pasang(p):return True
    if is_huawei(p) or is_non_huawei(p):return True
    if "samping" in p or "antena" in p or is_tdk_tau(p):return True
    if "parekaju" in p or "tampa" in p or "tercover" in p:return True
    if "pindah" in p or "pemindahan" in p:return True
    if "bobol" in p or "dicuri" in p or "jebol" in p or "scan" in p or "barcode" in p:return True
    if p.strip() in ["halo","hai","hi","halo kak","menu","admin","merah","huawei","bukan huawei","huawai","bukan","merek lain","pasang wifi","mau pasang","tdk ada","tidak ada","ga ada","gak ada","tidak","tdk","ada merah","5v5","tdk tau","tidak tau"]:return True
    if CHAT_STATE.get(phone) in ["menu","awaiting_modem_type","awaiting_los_answer"]:return True
    if p.strip() in ["1","2","3","4","5"] and CHAT_STATE.get(phone)=="menu":return True
    if any(k in p for k in WIFI+BILL):return True
    return False
def is_bill(pesan):return any(k in pesan.lower() for k in BILL)
def cari_nama(pesan):
    m=re.search(r"nama sy ([a-z]{3,15})",pesan.lower());return m.group(1).title() if m else None
def guide_huawei(n,t=""):
    return f"""{t}Oke siap Kak {n} , modemnya *Huawei* ya 📶\n\nAda 2 cara Kak, pakai *Cara 1* saja, paling gampang:\n\n*CARA 1 - FAST SETTING (paling gampang)*\n\n1. Buka browser ketik *192.168.100.1*\n2. Login:\n   Username: *root*\n   Password: *root1234*\n   (huruf kecil semua ya)\n3. Abis masuk, klik *Fast Setting* di pojok kanan atas\n4. Masuk ke *Wi-Fi configuration*\n   -> Ganti *2.4G Wi-Fi Password* Kak\n   -> Ganti juga *5G Wi-Fi Password* samakan ya minimal 8 hurup/angka ya\n   -> Nama wifi boleh tetap, tidak usah ganti\n   -> Klik *Next* biru di bawah\n5. Masuk ke *Change your login password*\n   -> ⚠️ *JANGAN ubah apa-apa di sini ya Kak*\n   -> Langsung klik *Skip* saja, ada di sebelah tombol Next\n6. Selesai Kak,    -> HP Kakak yang akan *terputus dari wifi*, karena passwordnya sudah berubah\n   -> Sambungkan ulang wifi Kakak pakai *password baru* yang tadi Kakak ganti\n\n*CARA 2 - ADVANCED (cara lama)*\n\n1. Buka browser ketik *192.168.100.1*\n2. Login: Username: *root*\n   Password: *root1234*\n3. Pilih menu *Advanced* di atas -> *WLAN* -> *2.4G Basic Network*\n   -> Pilih *SSID Index 1* (wifi rumah Kak)\n   -> ⚠️ *JANGAN pilih yang ada tulisan ARA.NET / Index 2, itu buat voucheran ya*\n4. Masih di *Advanced -> WLAN* -> *2.4G Advanced Network* -> Pilih *Index 1* yang sama -> *WPA PreSharedKey* -> Ganti password baru minimal 8 huruf\n5. Kalo ada 5G, ulangi langkah yang sama di *Advanced -> WLAN -> 5G Basic Network & 5G Advanced Network* -> Pilih *Index 1* -> Ganti juga biar sama\n6. Klik *Apply* Kak\n   ->  HP Kakak akan *terputus dari wifi* karena passwordnya sudah berubah\n   -> Sambungkan ulang wifi Kakak pakai *password baru* ya\n\n⚠️ *Ingat ya Kak, jangan ubah yang ada tulisan ARA.NET / Index 2*\n\nGimana Kak, berhasil? Pakai Cara 1 Fast Setting ya, habis itu sambungkan ulang pakai password baru{DISCLAIMER}"""
def guide_non(n,t=""):
    return f"""{t}Oke siap Kak {n} , modemnya *Merek lain* ya 📶\n\nNih caranya:\n\n1. Buka browser ketik *192.168.1.1*\n2. Login:\n   Username: *user*\n   Password: *user*\n   (huruf kecil semua ya*)\n3. Abis masuk, pilih menu *Network* di atas -> *WLAN* -> *SSID Settings*\n   -> Pilih *SSID1* (wifi rumah Kak)\n   -> ⚠️ *JANGAN pilih SSID2 yang ada tulisan ARA.NET, itu buat voucheran ya*\n   -> Ganti *SSID Name* kalo mau ganti nama wifi\n4. Masih di *Network -> WLAN* -> *Security* -> Pilih *SSID1* yang sama -> *WPA Passphrase* -> Ganti password baru minimal 8 huruf\n5. Kalo ada 5G, ulangi langkah yang sama di *Network -> WLAN -> SSID Settings 5G & Security 5G* -> Pilih *SSID1* (wifi rumah 5G) -> Ganti juga biar sama\n6. Klik *Save / Apply* Kak\n   -> HP Kakak akan *terputus* karena password berubah\n   -> Sambungkan ulang wifi pakai *password baru* ya\n\n⚠️ *Ingat ya Kak, jangan ubah yang ada tulisan ARA.NET / SSID2*\n\nGimana Kak, berhasil?{DISCLAIMER}"""
def guide_pasang(n):
    return f"Siap Kak {n}, mau pasang AraNet ya? 📶\n\nUntuk wilayah yang telah tercover saat ini ada *Desa Parekaju dan Desa Tampa* ya Kak 🙏\nKalau Kakak di luar 2 desa itu, maaf belum bisa dulu ya Kak.\n\nKalau Kakak di Parekaju / Tampa, ini paketnya Kak:\n\n*Pasang baru Rp500.000* sudah termasuk 1 bulan!\n\nPilih paketnya Kak:\n1️⃣ *Rp170rb/bln*\n   max 3 HP, cocok buat rumahan kecil\n\n2️⃣ *Rp200rb/bln* ⭐ *Paling laris*\n   max 5 HP, cocok buat keluarga\n\n3️⃣ *Rp250rb/bln*\n   max 7 HP, cocok buat rame / kos / usaha\n\nMau paket mana Kak?\n\nKalau sudah pilih, kirim ya Kak:\n📍 Alamat lengkap rumah Kak\n📌 Shareloc Kak\n📸 Foto rumah Kak\n\nNanti Admin bantu cek lokasi dan jadwalkan pemasangannya ya Kak 🙏{DISCLAIMER}"
def guide_pindah(n):
    return f"Siap Kak {n}, mau pindah alamat pemasangan ya? 📶\n\nUntuk saat ini yang telah tercover ada *Desa Parekaju dan Desa Tampa* ya Kak 🙏\n\nCaranya gini Kak:\n1. Kirim *ID pelanggan* Kak\n2. Kirim *alamat baru* lengkap, masih di Parekaju / Tampa tidak Kak?\n3. Kirim *shareloc* alamat baru Kak\n4. Kirim *foto rumah baru* Kak\n\nNanti Admin cek dulu lokasinya tercover atau tidak, dan jadwalkan pindahnya ya Kak.\nKalau di luar Parekaju / Tampa, maaf belum bisa pindah dulu ya Kak 🙏\n\nKakak mau pindah ke mana Kak?{DISCLAIMER}"
def guide_bobol(n):
    return f"Siap Kak {n}, takut wifi dibobol / di-scan orang lain ya? 😊\n\nGini caranya Kak biar aman:\n\n1. *Ganti password wifi* yang baru, minimal 12 huruf, campur angka, jangan pakai nama / tanggal lahir\n2. *Jangan kasih / foto barcode QR wifi* Kak ke orang, itu sama saja kasih passwordnya\n3. *Jangan share password* ke orang yang tidak perlu\n4. Kalau masih ada yang ikut / bisa scan, ganti lagi passwordnya, yang lama otomatis keluar semua, barcode QR yang lama juga tidak berlaku lagi\n5. Pakai *WPA2 / WPA3* saja, jangan yang open / tanpa password\n\nMau ARA pandu ganti passwordnya Kak?\nModemnya *Huawei* atau *merek lain* Kak? Ketik *Huawei/Merek lain* ya, nanti ARA kasih caranya step by step{DISCLAIMER}"
def guide_tagihan(n):
    return f"Siap Kak {n}, cek pembayaran wifi Kakak di sini ya 📄\nhttps://wiku.app/member/223825251\nDi sini bisa lihat tagihan dan status pembayaran Kakak ya.\nLogin pakai ID & Password Kakak ya. Sudah bayar abaikan ya 🙏\nMau Admin? Ketik *admin*{DISCLAIMER}"
def tanya_gambar(phone,img,cap=""):
    nama=NAMA_CUSTOMER.get(phone,"");riw=CHAT_MEMORY.get(phone,[]);state=CHAT_STATE.get(phone,"")
    img_data=img
    try:
        r=requests.get(img,headers={"Authorization":f"Bearer {API_CO_KEY}"},timeout=20)
        if r.status_code==200 and len(r.content)>1000:
            img_data=f"data:image/jpeg;base64,{base64.b64encode(r.content).decode()}";print(f"GAMBAR OK {len(r.content)}")
        else:print(f"GAMBAR GAGAL {r.status_code} {img[:120]}")
    except Exception as e:print(f"GAMBAR ERROR {e}")
    prompt=f"""Kamu ARA AraNet. Lihat gambar modem ini. Antena di SAMPING = HUAWEI 5V5. Antena di ATAS/BAWAH = MEREK LAIN. Sebut LOS merah/hijau. Caption:{cap} Riwayat:{riw[-6:]} Jawab santai 4 baris."""
    for model in [VISION_MODEL,"meta-llama/llama-3.2-11b-vision-preview","meta-llama/llama-3.2-90b-vision-preview","meta-llama/llama-4-scout-17b-16e-instruct"]:
        try:
            c=client.chat.completions.create(model=model,messages=[{"role":"user","content":[{"type":"text","text":prompt},{"type":"image_url","image_url":{"url":img_data}}]}],temperature=0.3,max_tokens=300)
            ans=c.choices[0].message.content.strip();print(f"VISION OK {model} {ans[:200]}")
            if ans and len(ans)>20:
                if state=="awaiting_modem_type":
                    low=ans.lower()
                    if "huawei" in low and "zte" not in low:
                        CHAT_STATE[phone]="";t=guide_huawei(nama,"(Dari fotonya *Huawei 5v5* ya 😉)\n\n");simpan(phone,cap or "[foto modem]",t);return t
                    if "zte" in low or "fiberhome" in low:
                        CHAT_STATE[phone]="";t=guide_non(nama,"(Dari fotonya *selain Huawei* ya 😉)\n\n");simpan(phone,cap or "[foto modem]",t);return t
                if DISCLAIMER.strip() not in ans:ans+=DISCLAIMER
                simpan(phone,cap or "[foto]",ans);return ans
        except Exception as e:print(f"VISION ERROR {model}: {e}")
    CHAT_STATE[phone]="awaiting_modem_type"
    fb=f"Siap Kak {nama}, foto sudah diterima 📸 Itu *Huawei* atau *merek lain* Kak? Ketik *Huawei/Merek lain* ya{DISCLAIMER}";simpan(phone,cap or "[foto]",fb);return fb
def tanya_ai(phone,pesan):
    if not client:return None
    nb=cari_nama(pesan)
    if nb:NAMA_CUSTOMER[phone]=nb
    nama=NAMA_CUSTOMER.get(phone,"");riw=CHAT_MEMORY.get(phone,[]);state=CHAT_STATE.get(phone,"");pc=pesan.lower();orig=pesan.strip()
    def jawab(t):simpan(phone,pesan,t);return t
    if is_wifi(pesan,phone) and len(pesan)>5:save_learning(pesan,get_kat(pesan))
    if "bobol" in pc or "dicuri" in pc or "jebol" in pc or "scan" in pc or "barcode" in pc or "qr" in pc:
        CHAT_STATE[phone]="awaiting_modem_type";return jawab(guide_bobol(nama))
    if "pindah" in pc or "pemindahan" in pc:CHAT_STATE[phone]="";return jawab(guide_pindah(nama))
    if is_bill(pesan):CHAT_STATE[phone]="";return jawab(guide_tagihan(nama))
    if is_pasang(pc):CHAT_STATE[phone]="";return jawab(guide_pasang(nama))
    if state=="awaiting_modem_type":
        if "samping" in pc:
            CHAT_STATE[phone]="";return jawab(guide_huawei(nama,"(Oke Kak, antena samping itu *Huawei* ya 😉)\n\n"))
        if "atas" in pc or "bawah" in pc:
            CHAT_STATE[phone]="";return jawab(guide_non(nama,"(Oke Kak, antena atas/bawah itu *Merek lain* ya 😉)\n\n"))
        if is_tdk_tau(pc):
            return jawab(f"Oke Kak {nama}, tidak apa-apa 😊\n\nLihat antenanya saja Kak:\n- Kalau antena di *samping* kiri/kanan, itu *Huawei*\n- Kalau antena di *atas* / *bawah*, itu *Merek lain*\n\nCoba lihat sekarang Kak, antenanya di samping atau di atas/bawah?\nHabis itu ketik *Huawei* / *Merek lain* ya Kak{DISCLAIMER}")
        if is_huawei(pc) and "bukan" not in pc and "merek lain" not in pc:
            CHAT_STATE[phone]="";return jawab(guide_huawei(nama,f'(Maksud Kak "{orig}" itu *Huawei* ya 😉)\n\n' if "huawai" in pc else ""))
        if "merek lain" in pc or "zte" in pc or "fiberhome" in pc or "selain" in pc or pc.strip() in ["merek lain","merk lain","lain","zte","fiberhome"]:
            CHAT_STATE[phone]="";return jawab(guide_non(nama,f'(Oke "{orig}" berarti *selain Huawei* ya 😉)\n\n' if "merek lain" in pc else ""))
        return jawab(f"Siap Kak {nama}, itu *Huawei* atau *merek lain* Kak? Ketik *Huawei/Merek lain* ya{DISCLAIMER}")
    if is_non_huawei(pc) and any(k in pc for k in ["paswot","password","paswor","cara","ganti"]):
        CHAT_STATE[phone]="";return jawab(guide_non(nama))
    if "lampu merah" in pc or "los merah" in pc or ("merah" in pc and ("lampu" in pc or "modem" in pc)):
        CHAT_STATE[phone]="";return jawab(f"Baik Kak {nama}, lampu merah LOS = kabel fiber putus Kak 🙏\n1.Jangan tekuk kabel kuning\n2.Cabut adaptor 10dtk colok lagi tunggu 2menit\n3.Masih merah? Kirim ID+Foto+Shareloc ya{DISCLAIMER}")
    if "paswot" in pc or "password" in pc or "pasword" in pc or "paswor" in pc or "passwor" in pc or "ganti pas" in pc or ("ganti" in pc and ("wifi" in pc or "pas" in pc or "sandi" in pc)) or ("cara" in pc and "ganti" in pc):
        if is_huawei(pc):CHAT_STATE[phone]="";return jawab(guide_huawei(nama))
        if is_non_huawei(pc) and ("merek lain" in pc or "zte" in pc or "fiberhome" in pc):
            CHAT_STATE[phone]="";return jawab(guide_non(nama))
        CHAT_STATE[phone]="awaiting_modem_type"
        return jawab(f"Siap Kak {nama}, mau ganti password ya 📶 Itu *Huawei* atau *merek lain* Kak? Ketik *Huawei/Merek lain* ya{DISCLAIMER}")
    if is_huawei(pc) and len(pc)<20:CHAT_STATE[phone]="";return jawab(guide_huawei(nama))
    if is_non_huawei(pc) and len(pc)<25:
        CHAT_STATE[phone]="awaiting_modem_type";return jawab(f"Oke Kak {nama}, bukan Huawei ya? 😉 Mau ganti password? Ketik *Huawei/Merek lain* ya{DISCLAIMER}")
    if "pasang" in pc or "daftar" in pc:CHAT_STATE[phone]="";return jawab(guide_pasang(nama))
    if not is_wifi(pesan,phone):
        print(f"BUKAN WIFI DI AI {pesan}");return None
    q=f"{pesan} wifi modem router Indonesia cara mengatasi"
    if "lemot" in pc:q="wifi lemot penyebab cara mengatasi"
    web=cari_internet(q);print(f"WEB FINAL {q} -> {'ADA '+str(len(web)) if web else 'KOSONG'}")
    sysp=f"Kamu ARA AraNet Kak {nama} santai. Tugasmu: jawab pakai HASIL GOOGLE di bawah, ringkas relevan, jangan ngarang kalau google ada. Kalau google kosong, jawab pakai pengetahuan benar, lengkap.\n\nATURAN KERAS:\n- JANGAN berhenti di tengah, JANGAN tulis cuma '1.' lalu berhenti, selesaikan sampai habis\n- Baca riwayat JANGAN tanya ulang\n- HARAM sebut wiku jika bukan tagihan\n- Jawab 5-8 baris, per langkah per baris, rapi\n- JANGAN jawab lemot kalau user tidak tanya lemot\n\nHasil google:\n{web if web else 'KOSONG - jawab pakai pengetahuanmu, lengkap, per baris, jangan kepotong'}\n\nRiwayat:{riw[-10:]}\nUser:{pesan}"
    msgs=[{"role":"system","content":sysp}]+riw[-10:]+[{"role":"user","content":pesan}]
    try:
        c=client.chat.completions.create(model="openai/gpt-oss-20b",messages=msgs,temperature=0.4,max_tokens=500)
        ans=c.choices[0].message.content.strip()
        print(f"AI JAWAB: {ans[:400]}")
        if len(ans)<50 or ans.rstrip().endswith("1.") or ans.rstrip().endswith(":") or ans.rstrip().endswith("berikut:"):
            print("AI KEPOTONG, PAKAI FALLBACK")
            if web and len(web)>200:
                pot=re.sub(r"\s+"," ",web)[:900]
                ans=f"Baik Kak {nama}, ARA cari di Google ya 🙏\n\nDari hasil cari:\n{pot}\n\nIntinya gini Kak, coba ikuti itu ya. Masih bingung? Ketik *menu* / *admin* ya Kak"
            elif "lemot" in pc:
                ans=f"Baik Kak {nama}, lemot biasanya jauh dari modem/banyak perangkat/gangguan Kak.\nCoba cabut adaptor 10dtk colok lagi tunggu 2menit ya. Ada lampu merah LOS tidak Kak?"
            else:
                ans=f"Baik Kak {nama}, soal wifi Kak ya? Coba ganti password wifi yang baru minimal 12 huruf, jangan share ke orang, pakai WPA2 ya Kak.\nMau ARA pandu ganti passwordnya? Modemnya *Huawei* atau *merek lain* Kak?"
        if "wiku" in ans.lower() and not is_bill(pesan):ans=f"Baik Kak {nama}, gangguan ya? Ada LOS merah? Coba cabut adaptor 10dtk dulu ya 🙏"
        if DISCLAIMER.strip() not in ans:ans+=DISCLAIMER
        simpan(phone,pesan,ans);return ans
    except Exception as e:
        print(e)
        if "lemot" in pc:return jawab(f"Baik Kak {nama}, lemot bisa jauh dari modem/gangguan Kak. Cabut adaptor 10dtk ya, ada lampu merah tidak? Masih lemot kirim ID+foto ya{DISCLAIMER}")
        return jawab(f"Baik Kak {nama}, ada yang bisa ARA bantu soal wifi Kak? Ketik *menu* ya 🙏{DISCLAIMER}")
@app.route('/')
def home():return f"AraNet V44 DiamGambar FastSetting - Admin {len(ADMIN_MODE)} - {len(load_learning())} belajar"
@app.route('/learning')
def lb():return jsonify({"total":len(load_learning()),"data":load_learning()[-20:]})
@app.route('/admin-mode')
def la():return jsonify({"total":len(ADMIN_MODE),"data":{k:str(v) for k,v in ADMIN_MODE.items()}})
@app.route('/webhook',methods=['GET','POST'])
def webhook():
    if request.method=='GET':return request.args.get('hub.challenge') or "ok",200
    try:
        data=request.get_json(force=True);phone=None;text=None;img=None;cap=""
        if isinstance(data,dict) and 'data' in data:
            d=data['data'];phone=d.get('customer_phone') or d.get('from');txt=d.get('text')
            if isinstance(txt,dict):
                text=txt.get('body') or txt.get('caption') or "";img=txt.get('link') or txt.get('url') or txt.get('image_url')
            else:text=d.get('content') or txt
            cap=d.get('caption') or (text if isinstance(text,str) else "") or ""
            if not img:img=d.get('image_url') or d.get('media_url') or d.get('image') or d.get('photo') or d.get('url') or d.get('link')
            if not img and isinstance(d.get('media'),dict):img=d['media'].get('url') or d['media'].get('link')
            if isinstance(text,str) and text.startswith("http") and ("jpg" in text or "png" in text):img=text;text=""
            print(f"IN {phone} text={text} img={img} cap={cap} {str(d)[:400]}")
        if not phone:return jsonify({"status":"ok"}),200
        if not text and not img:return jsonify({"status":"ok"}),200
        if text and "wiku.app/member" in str(text) and "Halo Kak" in str(text):return jsonify({"status":"skip"}),200
        tc=str(text).strip() if text else "";tcl=tc.lower()
        if tcl in ["lanjut ai","lanjut","ai lagi"]:
            if phone in ADMIN_MODE:del ADMIN_MODE[phone]
            CHAT_STATE[phone]="";reply=f"Oke Kak {NAMA_CUSTOMER.get(phone,'')}, ARA lanjut ya 🙏 Ada yang bisa dibantu?{DISCLAIMER}";simpan(phone,tc,reply)
            requests.post("https://chat.api.co.id/api/v1/public/messages/send",headers={"Authorization":f"Bearer {API_CO_KEY}","Content-Type":"application/json"},json={"phone_number":phone,"channel":"whatsapp","message_type":"text","content":reply},timeout=20);return jsonify({"status":"ok"}),200
        if is_admin_command(tc):
            set_admin_mode(phone);CHAT_STATE[phone]="";reply=f"Oke Kak {NAMA_CUSTOMER.get(phone,'')} 👍 Mulai sekarang bicara langsung Admin ya. ARA diam sampai 00.00 malam ini, besok balas lagi. Silakan chat Admin 🙏"
            requests.post("https://chat.api.co.id/api/v1/public/messages/send",headers={"Authorization":f"Bearer {API_CO_KEY}","Content-Type":"application/json"},json={"phone_number":phone,"channel":"whatsapp","message_type":"text","content":reply},timeout=20);return jsonify({"status":"ok"}),200
        if is_admin_mode(phone):print(f"ADMIN DIAM {phone} {tc}");return jsonify({"status":"admin_mode"}),200
        if img:
            print(f"GAMBAR DIAM {phone} {cap} {img[:80]}")
            return jsonify({"status":"gambar_diam"}),200
        elif tcl in ["menu","start","ara","0","kembali"]:
            CHAT_STATE[phone]="menu";reply=f"Halo Kak {NAMA_CUSTOMER.get(phone,'')}! Saya ARA AI AraNet 🙏\nMau apa Kak?\n1️⃣ Tagihan\n2️⃣ Gangguan\n3️⃣ Pasang Baru\n4️⃣ Admin\n\nKetik angka / *admin* ya{DISCLAIMER}";simpan(phone,tc,reply)
            requests.post("https://chat.api.co.id/api/v1/public/messages/send",headers={"Authorization":f"Bearer {API_CO_KEY}","Content-Type":"application/json"},json={"phone_number":phone,"channel":"whatsapp","message_type":"text","content":reply},timeout=20);return jsonify({"status":"ok"}),200
        elif tcl in ["1","2","3","4","5"] and CHAT_STATE.get(phone)=="menu":
            CHAT_STATE[phone]=""
            if tcl=="1":reply=guide_tagihan(NAMA_CUSTOMER.get(phone,""))
            elif tcl=="2":CHAT_STATE[phone]="awaiting_los_answer";reply=f"Siap Kak, ada lampu merah LOS tidak? 🔴 Ketik *tdk ada* / *ada merah* ya{DISCLAIMER}"
            elif tcl=="3":reply=guide_pasang(NAMA_CUSTOMER.get(phone,""))
            else:set_admin_mode(phone);reply=f"Oke Kak, bicara Admin langsung ya. ARA diam sampai 00.00 🙏"
            if tcl not in ["4","5"]:simpan(phone,tc,reply)
        elif not is_wifi(tc,phone):print(f"BUKAN WIFI {tc}");return jsonify({"status":"ignored"}),200
        else:
            if tcl in ["halo","hai","hi","halo kak"]:
                CHAT_STATE[phone]="";reply=f"Halo Kak {NAMA_CUSTOMER.get(phone,'')}! Ada yang bisa ARA bantu? Ketik *menu* / *admin* ya{DISCLAIMER}";simpan(phone,tc,reply)
            else:reply=tanya_ai(phone,tc)
        if reply:
            requests.post("https://chat.api.co.id/api/v1/public/messages/send",headers={"Authorization":f"Bearer {API_CO_KEY}","Content-Type":"application/json"},json={"phone_number":phone,"channel":"whatsapp","message_type":"text","content":reply},timeout=20);print(f"OUT {reply}")
    except Exception as e:print(f"ERROR {e}")
    return jsonify({"status":"ok"}),200
