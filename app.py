def tanya_ai_gambar(phone, image_url, caption=""):
    nama = NAMA_CUSTOMER.get(phone,"")
    riwayat = CHAT_MEMORY.get(phone,[])
    state = CHAT_STATE.get(phone, "")
    caption_text = caption.strip() if caption else ""
    prompt_text = f"""
Kamu ARA AI AraNet. User Kak {nama}. Lihat gambar ini baik-baik.
Kalau ini foto MODEM:
- Sebutkan mereknya dengan JELAS di baris pertama: HUAWEI atau ZTE atau FIBERHOME atau TIDAK JELAS
- Sebutkan lampu apa saja yang nyala, terutama LOS/PON merah atau hijau
- Kalau LOS merah: bilang kabel fiber putus, suruh cabut colok 10 detik, jangan tekuk kabel kuning
Kalau ini foto RUMAH untuk pasang baru:
- Bilang sudah diterima, nanti teknisi cek coverage
Kalau ini SCREENSHOT:
- Baca tulisannya
Caption user: "{caption_text}"
Riwayat: {riwayat[-6:]}
Jawab santai 3-4 baris saja.
"""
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
                # V29+: Kalau lagi ditanya Huawei / Merek lain, langsung kasih panduan
                if state == "awaiting_modem_type":
                    low = ans.lower()
                    if "huawei" in low and "zte" not in low and "fiberhome" not in low:
                        CHAT_STATE[phone] = ""
                        teks = get_huawei_guide(nama, f'(Oke Kak, dari fotonya itu modem *Huawei* ya 😉)\n\n')
                        simpan_memory(phone, caption_text if caption_text else "[Kirim foto modem Huawei]", teks)
                        return teks
                    if "zte" in low or "fiberhome" in low or "merek lain" in low:
                        CHAT_STATE[phone] = ""
                        teks = get_non_huawei_guide(nama, f'(Oke Kak, dari fotonya itu *selain Huawei / ZTE-Fiberhome* ya 😉)\n\n')
                        simpan_memory(phone, caption_text if caption_text else "[Kirim foto modem ZTE]", teks)
                        return teks
                if DISCLAIMER.strip() not in ans: ans = ans + DISCLAIMER
                simpan_memory(phone, caption_text if caption_text else "[Kirim foto modem]", ans)
                return ans
        except Exception as e:
            last_err = e
            print(f"VISION ERROR model {model}: {e}")
            continue
    fallback = f"Siap Kak {nama}, fotonya sudah ARA terima ya 📸\n\nBiar ARA bantu lebih tepat, itu foto modemnya Huawei atau merek lain Kak? Ketik *Huawei* atau *Merek lain* ya, sama kirim ID Pelanggan Kakak 🙏{DISCLAIMER}"
    simpan_memory(phone, caption_text if caption_text else "[Kirim foto]", fallback)
    return fallback
