# TAMBAH DI ATAS, bareng PAUSED
PAUSED = {}
ADMIN_LAST_REPLY = {}
import time

# TAMBAH DI webhook(), tepat setelah dapat phone & text, SEBELUM cek is_wifi_related:

# --- AUTO-PAUSE: Kalau pesan ini DARI ADMIN (Kakak balas dari WA Bisnis HP) ---
# API.CO.ID akan kirim d['is_from_me'] = True kalau nomor sama
is_from_me = d.get('is_from_me') or d.get('from_me') or d.get('is_from_admin') or d.get('from_admin') or d.get('is_me')
if is_from_me:
    PAUSED[phone] = True
    ADMIN_LAST_REPLY[phone] = time.time()
    print(f"AUTO: Admin balas dari WA Bisnis HP -> PAUSED {phone}")
    return jsonify({"status":"paused_admin_reply"}),200

# --- AUTO-PAUSE: Kalau pelanggan chat lagi, cek Admin baru balas < 30 menit? ---
if phone in ADMIN_LAST_REPLY:
    selisih = time.time() - ADMIN_LAST_REPLY[phone]
    if selisih < 1800: # 30 menit
        print(f"AUTO-PAUSE: Admin baru balas {int(selisih/60)} menit lalu, Bot DIAM untuk {phone}")
        return jsonify({"status":"auto_paused"}),200
    else:
        # Sudah 30 menit Admin diam, Bot ambil alih lagi otomatis
        PAUSED.pop(phone, None)
        ADMIN_LAST_REPLY.pop(phone, None)
