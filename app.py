@app.route('/webhook', methods=['GET','POST'])
def webhook():
    if request.method=='GET': return request.args.get('hub.challenge') or "ok", 200
    try:
        data=request.get_json(force=True)
        print(f"WEBHOOK MASUK: {data}") # biar kelihatan di log Render

        # --- ANTI-LOOP WAJIB: Cek event dari API.CO.ID ---
        # Kalau event-nya Message Sent / outgoing, itu pesan keluar, BUKAN dari pelanggan
        event_raw = str(data).lower()
        is_sent_event = any(x in event_raw for x in ["message_sent", "message sent", '"type": "sent"', '"direction": "outgoing"', '"direction":"outgoing"', "outgoing"])
        # Kalau data ada field event/type, cek juga
        evt = ""
        if isinstance(data, dict):
            evt = str(data.get('event','') or data.get('type','') or data.get('event_type','')).lower()

        if "sent" in evt or is_sent_event:
            # Ini pesan keluar. Bedakan: Bot sendiri atau Admin?
            # Kalau isinya ada tulisan ARA AI, itu pesan BOT sendiri -> DIAM, jangan dibalas, jangan di-pause
            txt_cek = str(data).lower()
            if "ara ai masih dalam proses belajar" in txt_cek or "saya ara ai" in txt_cek:
                print("ANTI-LOOP: Pesan Bot sendiri, DIABAIKAN")
                return jsonify({"status":"ignore_own_bot_msg"}),200
            # Kalau bukan pesan Bot, berarti pesan ADMIN dari WA Bisnis HP -> PAUSE pelanggan itu
            # Cari nomor pelanggan di data
            phone_tmp = None
            if isinstance(data, dict) and 'data' in data:
                d_tmp = data['data']
                phone_tmp = d_tmp.get('customer_phone') or d_tmp.get('to') or d_tmp.get('phone_number') or d_tmp.get('to_number')
            if phone_tmp:
                PAUSED[phone_tmp] = True
                ADMIN_LAST_REPLY[phone_tmp] = time.time()
                print(f"AUTO-PAUSE: Admin balas -> PAUSED {phone_tmp}")
            return jsonify({"status":"paused_admin_reply"}),200

        # --- Lanjutan kode lama Kakak dari sini, TIDAK diubah ---
        phone=text=None
        if isinstance(data, dict) and 'data' in data:
            d=data['data']
            phone=d.get('customer_phone') or d.get('from')
            txt_obj=d.get('text')
            text=txt_obj.get('body') if isinstance(txt_obj, dict) else d.get('content') or txt_obj
            # Kalau masih ada is_from_me, langsung pause juga
            is_from_me = d.get('is_from_me') or d.get('from_me') or d.get('is_from_admin')
            if is_from_me:
                if phone:
                    PAUSED[phone] = True
                    ADMIN_LAST_REPLY[phone] = time.time()
                return jsonify({"status":"paused_admin_reply"}),200
        if not phone or not text: return jsonify({"status":"ok"}),200
        # ... dst kode V23 Kakak lanjut di bawahnya persis seperti sebelumnya ...
