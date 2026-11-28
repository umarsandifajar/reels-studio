REELS STUDIO
Template + thumbnail (dengan animasi) + slide CTA + musik pelan, otomatis untuk semua clip.

=== WINDOWS ===
Setup (sekali saja):
  1. Install Python 3 dari python.org (centang "Add Python to PATH")
  2. Buka PowerShell, ketik:  winget install ffmpeg   (lalu buka ulang terminal)
Menjalankan: klik dua kali  Mulai.bat

=== MAC ===
Satu tombol: klik dua kali  Mulai.command
File itu mengecek Python dan FFmpeg, memasang yang kurang (FFmpeg lewat Homebrew),
lalu membuka Reels Studio di browser.

Pertama kali di Mac:
  1. Ekstrak zip, taruh foldernya di mana saja (mis. Documents).
  2. Klik KANAN Mulai.command -> Open -> Open.
     (Perlu sekali saja, karena file dari internet diperiksa dulu oleh macOS.
      Setelah itu cukup klik dua kali.)
  3. Kalau muncul jendela "Command Line Developer Tools", klik Install, tunggu selesai,
     lalu klik dua kali Mulai.command lagi. Itu cara Mac memasang Python 3.
  4. FFmpeg dipasang otomatis kalau Homebrew sudah ada. Kalau belum, jendela akan
     memberi tahu: pasang Homebrew dari https://brew.sh, lalu klik dua kali lagi.

Kalau Mac bilang "permission denied" atau file tidak bisa dibuka, buka Terminal, ketik:
  cd  (spasi, lalu seret folder reels-studio ke jendela Terminal, Enter)
  chmod +x Mulai.command
  xattr -d com.apple.quarantine Mulai.command
lalu klik dua kali lagi. Alternatif tanpa klik: di Terminal jalankan  python3 app.py

=== SETELAH JALAN (Windows & Mac) ===
Browser terbuka otomatis ke http://localhost:8765
Selesai pakai: tutup jendela terminal-nya (atau tekan Ctrl+C).

Semua berjalan di komputer kamu sendiri. Video tidak diunggah ke internet.

=== ALUR PAKAI ===
01 Aset tetap   : upload Template (PNG transparan), Slide CTA, dan Musik (opsional).
                  Setelah musik diupload muncul gelombang suara: geser penanda amber atau
                  ketik waktu mulai/selesai untuk memilih bagian lagu yang dipakai, lalu
                  klik "Putar bagian ini" untuk mencoba. Kalau bagian terpilih lebih pendek
                  dari video, otomatis diulang. Volume diatur di bagian 04.
                  Tersimpan di folder assets/, jadi tidak perlu upload ulang.
                  Template/CTA khusus 4:5 itu opsional. Kalau kosong, versi utama
                  di-crop dari tengah.
02 Clip & thumbnail:
                  Seret semua clip + gambar thumbnail POLOS sekaligus.
                  Nama yang sama otomatis dipasangkan (clip-01.mp4 + clip-01.jpg).
                  Kalau tidak cocok, klik kotak thumbnail di baris clip untuk memilih manual.
                  Thumbnail boleh 9:16 atau 4:5.
                  Di setiap kartu clip ada 3 isian:
                    Judul               otomatis dari nama file, bebas diedit
                                        (Enter = baris baru, *kata* = diberi warna aksen)
                    Source di video     teks kecil di atas judul pada video
                    Source di thumbnail teks kecil di atas judul pada thumbnail
                  Ada toggle "Semua clip" (geser kanan = aktif) di tiga tempat:
                    - Source di video      - Source di thumbnail      - Gambar thumbnail
                  Aktif = apa pun yang diisi/dipilih di satu clip langsung berlaku ke semua clip.
                  Teks source juga tersimpan sebagai teks bawaan, jadi clip yang ditambah
                  belakangan (atau besok) terisi otomatis. Gambar thumbnail tidak bisa
                  disimpan antar sesi (browser tidak boleh menyimpan file), jadi pilih lagi
                  tiap sesi. Clip yang ditambah saat toggle gambar aktif otomatis memakai
                  gambar yang sama. Ketiga toggle berdiri sendiri-sendiri.
   Kalau kamu menambah beberapa clip, klik kartu clip mana pun: pratinjau di bagian 03
   dan 04 langsung berganti ke clip itu (kartu terpilih diberi tanda "Sedang dipratinjau").
03 Judul & source:
                  (tab pertama: thumbnail, tab kedua: video)
                  Ada dua tab dengan pengaturan yang sama: "Judul di video" dan
                  "Judul di thumbnail". Pratinjau langsung tampil di sebelah kanan.
                  - Font judul, ukuran font, tinggi gradient, opacity gradient (makin tinggi makin gelap)
                  - Geser kiri/kanan dan naik/turun (default mengikuti contoh thumbnail)
                  - Rata teks, huruf kapital, warna gradient / aksen / teks source
                  - Logo source: Garis, YouTube, TikTok, Instagram, atau Tanpa
                  - Teks source bawaan: terisi otomatis ke semua clip (bisa diubah per clip)
                  - Tombol "Salin gaya dari ..." untuk menyamakan video dan thumbnail
                  Urutan layer di video:
                    clip -> gradient + judul -> template -> thumbnail (3 detik pertama)
                  Jadi judul berada DI BAWAH thumbnail, tidak bertabrakan dengannya, dan
                  hilang sebelum slide CTA. Di tab video ada pilihan menaruh judul
                  di atas template kalau perlu.
                  Judul di thumbnail ikut beranimasi bersama gambarnya.
                  Mau pakai thumbnail yang sudah jadi (ada teksnya)? Matikan saklar
                  "Tampilkan judul di thumbnail".
04 Gaya         : ukuran (default 9:16), lama thumbnail, animasi masuk/keluar,
                  CTA, musik.
                  "Posisi gambar thumbnail":
                    Otomatis   = rasio sama -> isi penuh; beda rasio (misal 4:5 di
                                 canvas 9:16) -> di tengah tanpa di-crop
                    Isi penuh  = selalu menutup frame (bisa ter-crop)
                    Pas di tengah = selalu utuh di tengah, template tetap kelihatan

Lalu:
  [Cek dulu]     render draft kecil yang cepat + gambar 7 frame (thumbnail masuk |
                 thumbnail penuh | thumbnail keluar | judul video masuk | isi video |
                 judul video keluar | CTA) + video draft yang bisa diputar.
                 Ini cara memastikan hasil sesuai SEBELUM render final.
  [Render final] hasil penuh 1080 px, bisa diunduh satu-satu atau .zip.
                 Tersimpan juga di folder output/<tanggal_jam>/

=== ANIMASI TEKS (judul + source) ===
Di bagian 03 ada blok "Animasi teks" yang berlaku untuk tab yang sedang dibuka:
  Tab "Judul di thumbnail": teks thumbnail, tampil selama thumbnail.
  Tab "Judul di video"    : teks video. Animasi MASUK mulai tepat setelah thumbnail
                            selesai, dan animasi KELUAR selesai tepat sebelum slide CTA.
  Masuk : Tanpa, Fade, Naik, Turun, Dari kiri, Dari kanan
  Keluar: Tanpa, Fade, Naik, Turun, Ke kiri, Ke kanan
  (Naik/Turun/Kiri/Kanan = geser pendek sambil memudar)
  Kecepatan 0.2 - 1.5 detik.
  Berurutan: source muncul dulu, judul menyusul sekitar 0.15 detik. Saat keluar
  urutannya dibalik (judul pergi dulu).
Setiap tab punya pengaturan animasi sendiri. Default semuanya "Tanpa".
Gradient di video tetap statis (hanya teksnya yang bergerak). Gradient thumbnail ikut
animasi gambar thumbnail (bagian 04).
Pratinjau gerak di bagian 04 menampilkan urutan lengkap: thumbnail dulu, lalu video.

=== ANIMASI GAMBAR THUMBNAIL ===
(Default: Tanpa animasi.)
Masuk : Fade, Zoom (zoom-in + fade), Geser dari bawah / atas / kiri / kanan, atau Tanpa
Keluar: Fade, Zoom (membesar sambil hilang), Geser ke bawah / atas / kiri / kanan, atau Tanpa
Kecepatan animasi bisa diatur 0.2 - 1.5 detik.

=== FONT ===
Pilihan font memakai Google Fonts, jadi perlu internet saat membuka halaman.
Kalau offline atau mau font brand sendiri, upload file .ttf / .otf di
"Aset opsional" (bagian 01). Font itu muncul sebagai pilihan "Font saya".

=== VERSI TERMINAL (opsional, untuk batch tanpa browser) ===
Taruh clip + thumbnail (nama sama) di folder input/, lalu:
  python make_reels.py --check
  python make_reels.py
  python make_reels.py --music --ratio both --only clip-01 clip-02
Memakai aset dan pengaturan yang sama dengan web app (assets/ dan settings.json).
Catatan: judul/source hanya tersedia di web app. Versi terminal tidak menulis judul.

=== TIPS ===
- Kalau port 8765 terpakai, otomatis pindah ke port berikutnya (lihat alamat di terminal).
- Hasil render 4:5 dan 9:16 sekaligus: pilih "Keduanya" di Ukuran hasil.
