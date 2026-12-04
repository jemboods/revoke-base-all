# Panduan Revoke ALL — Base (Termux)

Satu tool simpel khusus **Base (chainId 8453)** untuk **satu wallet**, sekali jalan:

1. **Cabut delegasi EIP-7702** (kalau wallet terdelegasi)
2. **Revoke semua allowance token ERC-20** yang masih aktif (di-set ke 0)

Tanpa library tambahan — cukup Python bawaan Termux. Chain dan RPC sudah tertanam di script, tidak ada file config chain. Kamu cuma isi private key, jalanin, ketik `REVOKE`.

**Mode sponsor (opsional):** kalau wallet yang mau dibersihkan saldonya 0, cabut delegasinya bisa dibayari wallet rescue lain. Isi `sponsor.txt` dengan private key wallet sponsor yang ada ETH Base-nya — wallet utama cukup tanda tangan, saldo 0 pun delegasinya bisa bersih. Allowance tidak ikut disponsori (revoke `approve` memang harus dari wallet pemilik dan bayar gas sendiri), jadi untuk allowance wallet utama tetap butuh sedikit ETH.

---

## Yang dibutuhkan

1. HP Android + Termux (resmi: https://termux.dev/en/ — ambil dari F-Droid atau GitHub, JANGAN dari Play Store).
2. File `revoke-base-all.zip` ini.
3. Wallet terisi **sedikit ETH di Base** buat gas. Fee di Base sangat murah: cabut delegasi ≈ 0.0000006 ETH, tiap revoke allowance ≈ 0.0000004 ETH (saat panduan ini ditulis, gas Base ±0.006 gwei — total semuanya biasanya di bawah Rp100). Isi 0.001 ETH saja sudah lebih dari cukup buat puluhan revoke.

## Langkah 1 — Siapkan Termux (sekali saja)

Buka Termux, jalankan satu-satu:

```
pkg update -y
```

```
pkg upgrade -y
```

```
pkg install -y python unzip nano
```

## Langkah 2 — Taruh file tool-nya

Unzip `revoke-base-all.zip` di folder Download HP kamu, lalu di Termux:

```
termux-setup-storage
```

```
cd ~/storage/downloads/revoke-base-all
```

## Langkah 3 — Install (sekali saja)

```
bash install.sh
```

Kalau muncul `SELFTEST OK`, tool sehat.

## Langkah 4 — Isi privatekey.txt

```
nano privatekey.txt
```

Hapus baris komentarnya, isi **satu** private key wallet yang mau dibersihkan. Simpan: `Ctrl+X`, `Y`, Enter.

> PERINGATAN: file ini sama dengan kunci wallet. Isi hanya di HP sendiri, jangan kirim ke siapa pun lewat chat/email/cloud, jangan screenshot.

## Langkah 5 — Jalankan

Opsional dulu: kalau mau pakai mode sponsor buat cabut delegasi, isi `sponsor.txt` (`nano sponsor.txt`) dengan private key wallet rescue. Kosongkan saja kalau tidak pakai.

```
bash run.sh
```

Tool akan:

1. Konek ke RPC Base, menampilkan alamat wallet + saldo gas. Cek alamatnya benar.
2. Menampilkan status delegasi: `TERDELEGASI ke ...` atau polos.
3. Mencari allowance aktif (lewat Blockscout + scan log Approval), lalu **memverifikasi satu-satu on-chain** — yang tampil hanya yang allowance-nya benar-benar masih di atas 0.
4. Menampilkan rencana + estimasi fee. Ketik persis **`REVOKE`** (huruf besar) untuk eksekusi semua. Selain kata itu, tidak ada transaksi yang dikirim.
5. Eksekusi berurutan: cabut delegasi dulu (transaksi tipe-4), lalu approve 0 untuk tiap allowance. Setiap langkah diverifikasi ulang setelah terkonfirmasi.

## Langkah 6 — Verifikasi

Jalankan lagi `bash run.sh`. Wallet yang berhasil harus tampil bersih: delegasi polos, tidak ada allowance aktif.

## Kalau ada masalah

- **Saldo gas 0** — isi ETH Base dulu sedikit, revoke apa pun butuh gas.
- **Di rencana tertulis "gas dibayar WALLET SENDIRI" padahal mau pakai sponsor** — mode sponsor tidak aktif: `sponsor.txt` belum diisi key yang valid, atau kamu masih pakai versi tool sebelum ada sponsor. Ambil versi terbaru (`git pull` / clone ulang), isi `sponsor.txt`, jalankan lagi. Tool versi terbaru juga berhenti sendiri sebelum eksekusi kalau pembayar gas saldonya 0, jadi tidak ada lagi gagal `insufficient funds` di tengah.
- **Allowance tidak muncul padahal yakin ada** — sumber daftarnya Blockscout + scan log; RPC publik kadang menolak scan log lebar dan Blockscout bisa saja belum indeks. Coba jalankan lagi nanti, atau revoke manual lewat revoke.cash dengan wallet yang sama.
- **Transaksi gagal** — biasanya gas/saldo; jalankan lagi dan baca pesan errornya.

## Batasan

- Khusus Base dan khusus satu wallet (baris key pertama di `privatekey.txt`).
- Allowance yang dicari: ERC-20 saja (bukan approval NFT / Permit2). Scan log menjangkau 100.000 blok ke belakang; approval yang jauh lebih tua mengandalkan data Blockscout.
- Cabut delegasi bisa self-sponsored atau dibayari wallet sponsor milikmu sendiri (`sponsor.txt`); tidak ada paymaster pihak ketiga.
