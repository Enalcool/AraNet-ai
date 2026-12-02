# ================== KIRIM TANPA ANGKA - NATURAL ==================
def kirim_pesan(phone, text, buttons=None):
    url="https://chat.api.co.id/api/v1/public/messages/send"
    headers={"Authorization": f"Bearer {API_CO_KEY}", "Content-Type": "application/json"}
    if buttons:
        try:
            payload_interactive = {
                "phone_number": phone,
                "channel": "whatsapp",
                "message_type": "interactive",
                "content": {
                    "type": "button",
                    "body": {"text": text},
                    "footer": {"text": "Pilih jawaban 👇"},
                    "action": {"buttons": [{"type": "reply", "reply": {"id": b["id"], "title": b["title"][:20]}} for b in buttons]}
                }
            }
            r = requests.post(url, headers=headers, json=payload_interactive, timeout=20)
            if r.status_code in [200,201,202]:
                return True
        except:
            pass
    payload = {"phone_number": phone, "channel": "whatsapp", "message_type": "text", "content": text}
    requests.post(url, headers=headers, json=payload, timeout=20)
    return True

@app.route('/webhook', methods=['GET','POST'])
def webhook():
    if request.method=='GET': return request.args.get('hub.challenge') or "ok", 200
    try:
        data=request.get_json(force=True)
        phone=text=None
        if isinstance(data, dict) and 'data' in data:
            d=data['data']
            phone=d.get('customer_phone') or d.get('from')
            txt_obj=d.get('text')
            text=txt_obj.get('body') if isinstance(txt_obj, dict) else d.get('content') or txt_obj
            if not text:
                text = d.get('button_reply',{}).get('id') or d.get('interactive',{}).get('button_reply',{}).get('id')
        if not phone or not text: return jsonify({"status":"ok"}),200
        
        tc=str(text).strip()
        pc_norm = normalize_text(tc)
        print(f"IN: {tc} -> NORM: {pc_norm} | STATE: {CHAT_STATE.get(phone)}")

        if not is_wifi_related(tc):
            # Kalau lagi tanya gangguan/ password, jangan di-ignore walau cuma bilang tdk/ya/bukan
            if pc_norm in ["ya","tidak","tidak ada","ya huawei","bukan huawei","bukan","ada","tidak_ada","ada_merah"]:
                pass
            else:
                return jsonify({"status":"ignored"}),200

        nama = NAMA_CUSTOMER.get(phone,"")
        state = CHAT_STATE.get(phone,"")

        # ===== PRIORITAS 1: JAWABAN GANGGUAN - NATURAL =====
        if state == "awaiting_los_answer":
            # Pelanggan jawab: tdk ada / tidak ada / ga ada / gak ada / tidak / ndak ada
            if "tidak ada" in pc_norm or pc_norm in ["tidak","tidak_ada","ga ada","gak ada"]:
                CHAT_STATE[phone] = ""
                kirim_pesan(phone, f"""Oke siap Kak {nama}, kalau *tidak ada* lampu merah LOS/PON berarti kabel aman ya 🙏 (ARA paham 'Tdk ada' = Tidak ada 😉)

Coba gini Kak:
1. Cabut adaptor modem 10 detik, colok lagi, tunggu 2 menit
2. Cek lampu PON/Internet kedip hijau?

Internetnya masih tidak konek atau lemot Kak?"""+DISCLAIMER)
                return jsonify({"status":"ok"}),200
            
            # Pelanggan jawab: ada / ada merah / iya ada / ya
            if "ada" in pc_norm and ("merah" in pc_norm or pc_norm in ["ya","iya","ada","ada_merah","iya ada"]):
                # Bedakan ya untuk ada merah vs ya huawei
                if "huawei" not in pc_norm:
                    CHAT_STATE[phone] = ""
                    kirim_pesan(phone, f"Baik Kak {nama}, kalau ada lampu merah LOS menyala itu berarti kabel fiber putus / sinyal hilang Kak 🙏\n\n1. Jangan tekuk kabel kuning kecil\n2. Cabut adaptor modem 10 detik, colok lagi, tunggu 2 menit\n3. Kalau masih merah, kirim ID Pelanggan + Foto modem + Shareloc ya, teknisi cek segera."+DISCLAIMER)
                    return jsonify({"status":"ok"}),200

        # ===== PRIORITAS 2: JAWABAN GANTI PASSWORD - NATURAL =====
        if state == "awaiting_modem_type":
            if pc_norm in ["ya","iya","ya huawei","iya huawei","huawei","ya_huawei"]:
                CHAT_STATE[phone] = ""
                kirim_pesan(phone, get_huawei_guide(nama))
                return jsonify({"status":"ok"}),200
            
            if pc_norm in ["bukan","bukan huawei","bukan_huawei","merek lain","merk lain","tidak huawei"]:
                CHAT_STATE[phone] = ""
                kirim_pesan(phone, get_non_huawei_guide(nama, f'(Oke Kak, "{tc}" berarti *selain Huawei* ya 😉)\n\n' if "buka" in tc.lower() else ""))
                return jsonify({"status":"ok"}),200

        # ===== TANPA ANGKA LAGI - CUMA KATA NATURAL =====
        # Gangguan
        if "gangguan" in pc_norm or "internet mati" in pc_norm or "tidak bisa konek" in pc_norm or "los" in pc_norm:
            CHAT_STATE[phone] = "awaiting_los_answer"
            kirim_pesan(phone, f"Siap Kak, apakah ada lampu merah LOS/PON di modem Kak? 🔴\n\nKirim ID Pelanggan + Foto modem + Shareloc ya.", 
                        [{"id":"ada_merah","title":"Ya, Ada Merah"},{"id":"tidak_ada","title":"Tidak Ada"}])
            return jsonify({"status":"ok"}),200

        # Pasang baru
        if "pasang" in pc_norm and ("wifi" in pc_norm or "baru" in pc_norm or "daftar" in pc_norm):
            kirim_pesan(phone, get_pasang_baru_guide(nama),
                        [{"id":"paket_170","title":"Paket 170rb"},{"id":"paket_200","title":"Paket 200rb"},{"id":"paket_250","title":"Paket 250rb"}])
            return jsonify({"status":"ok"}),200

        # Ganti password
        if "ganti password" in pc_norm or "ganti sandi" in pc_norm or "cara ganti" in pc_norm:
            if "huawei" in pc_norm and "bukan" not in pc_norm:
                CHAT_STATE[phone] = ""
                kirim_pesan(phone, get_huawei_guide(nama))
                return jsonify({"status":"ok"}),200
            if "bukan huawei" in pc_norm:
                CHAT_STATE[phone] = ""
                kirim_pesan(phone, get_non_huawei_guide(nama))
                return jsonify({"status":"ok"}),200
            
            CHAT_STATE[phone] = "awaiting_modem_type"
            kirim_pesan(phone, f"Siap Kak {nama}, mau ganti password wifi ya 📶\n\nBoleh tau modemnya apa Kak? Biar ARA jelasin sesuai modemnya ya 🙏",
                        [{"id":"ya_huawei","title":"Ya, Huawei"},{"id":"bukan_huawei","title":"Bukan, Merek Lain"}])
            return jsonify({"status":"ok"}),200

        # Tagihan
        if "tagihan" in pc_norm or "wiku" in pc_norm or "bayar" in pc_norm:
            kirim_pesan(phone, f"Tagihan Kak 📄\nhttps://wiku.app/member/223825251\nLogin pakai ID Pelanggan ya Kak."+DISCLAIMER)
            return jsonify({"status":"ok"}),200

        if pc_norm in ["halo","hai","halo kak","menu"]:
            kirim_pesan(phone, f"Halo Kak {nama}! Saya ARA AI dari AraNet 🙏\n\nAda yang bisa ARA bantu hari ini?\n\nKetik: *gangguan*, *ganti password*, atau *pasang baru* ya Kak 🙏", 
                        [{"id":"gangguan","title":"📶 Gangguan"},{"id":"ganti_password","title":"🔑 Ganti Password"},{"id":"pasang_baru","title":"📦 Pasang Baru"}])
            return jsonify({"status":"ok"}),200

    except Exception as e: 
        print(f"ERROR {e}")
    return jsonify({"status":"ok"}),200
