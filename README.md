# Revoke ALL — Base (Termux, Python)

---

# 🇮🇩 Bahasa Indonesia

Satu tool simpel khusus **Base (chainId 8453)** untuk **satu wallet**, jalan di **Termux** (Android), sekali jalan mengerjakan dua hal:

1. **Cabut delegasi EIP-7702** (kalau wallet terdelegasi)
2. **Revoke semua allowance token ERC-20** yang masih aktif (di-set ke 0)

- **Tanpa library tambahan** — Python standard library saja (keccak-256, ECDSA secp256k1, RLP, tanda tangan transaksi ditulis sendiri di dalam script), jadi **tidak perlu `pip install` apa pun**
- **Tanpa config chain** — Base dan RPC-nya sudah tertanam di script; kamu cuma isi private key di `privatekey.txt`
- **Mode sponsor (opsional)** — cabut delegasi bisa dibayari wallet rescue lain lewat `sponsor.txt`: wallet utama cukup tanda tangan, saldo 0 pun delegasinya bisa bersih (allowance tetap bayar gas sendiri, memang begitu aturan `approve`)
- **Aman** — tidak ada transaksi sebelum kamu ketik `REVOKE`; daftar allowance dicari lewat Blockscout + scan log Approval, lalu **setiap kandidat diverifikasi on-chain** (`allowance()`) sebelum direvoke; setiap transaksi diverifikasi ulang setelah terkonfirmasi
- **Fee receh** — gas Base sangat murah: cabut delegasi ≈ 0.0000006 ETH, tiap revoke allowance ≈ 0.0000004 ETH (tergantung harga gas saat eksekusi)

> Tool ini menggabungkan dua hal yang berbeda: delegasi EIP-7702 dan allowance ERC-20 — keduanya dibersihkan dalam satu kali jalan.

## Versi Web (tanpa install, tanpa clone)

Buka **[jemboods.github.io/revoke-base-all](https://jemboods.github.io/revoke-base-all/)** dari browser wallet kamu (MetaMask / Rabby / Coinbase Wallet), konek wallet, lalu cabut delegasi + revoke allowance dari situ. Tidak pernah meminta private key — semua tanda tangan di wallet kamu. Versi Termux di bawah tetap ada buat yang lebih nyaman pakai script (atau wallet-nya belum mendukung tanda tangan authorization 7702 di web).

## Cara Install di Termux

### 1. Install Termux

Install Termux dari sumber resminya (jangan dari Play Store — versi Play Store sudah tidak dirawat):

- Situs resmi: [termux.dev](https://termux.dev/en/)
- F-Droid: [f-droid.org/en/packages/com.termux](https://f-droid.org/en/packages/com.termux/)
- GitHub (APK resmi): [github.com/termux/termux-app/releases](https://github.com/termux/termux-app/releases)

### 2. Buka Termux, update paketnya dulu (dari nol banget)

Begitu Termux pertama kali dibuka, jalankan ini satu-satu:

```
pkg update -y
```

```
pkg upgrade -y
```

Kalau di tengah muncul pertanyaan pilihan (Y/n atau pilihan file konfigurasi), tekan Enter saja / pilih default.

Catatan: `pkg` itu pembungkus `apt` di Termux, jadi perintah ini sama dengan `apt update` dan `apt upgrade`. Pakai salah satu saja, hasilnya sama.

### 3. Install paket yang dibutuhkan

```
pkg install -y python git nano unzip
```

- `python` — buat jalanin tool-nya
- `git` — buat clone repo ini
- `nano` — buat edit `privatekey.txt`
- `unzip` — buat buka file ZIP (kalau kamu pakai cara ZIP di langkah berikutnya)

### 4. Ambil file tool-nya

Cara clone dari GitHub, langsung di Termux:

```
git clone https://github.com/jemboods/revoke-base-all.git
```

```
cd revoke-base-all
```

Atau kalau kamu dapat file ZIP-nya: unzip di folder Download, lalu dari Termux:

```
termux-setup-storage
```

```
cd ~/storage/downloads/revoke-base-all
```

### 5. Jalankan script install (sekali saja)

```
bash install.sh
```

Script ini menginstall Python (kalau belum ada) dan menjalankan tes internal tool. Kalau muncul tulisan `SELFTEST OK`, tool sehat — tesnya memverifikasi hitungan keccak, tanda tangan authorization EIP-7702, dan transaksi tipe-4 secara kriptografis (ecrecover).

### 6. Isi `privatekey.txt`

```
nano privatekey.txt
```

Hapus baris komentarnya, lalu isi **satu** private key wallet yang mau dibersihkan. Simpan: `Ctrl+X`, `Y`, Enter.

> ⚠️ **PERINGATAN:** file ini sama dengan kunci wallet kamu. Isi hanya di HP kamu sendiri. Jangan kirim file ini atau isinya ke siapa pun lewat chat, email, atau cloud. Jangan screenshot. File `privatekey.txt` di repo ini hanya berisi komentar contoh — key asli tidak pernah ikut ter-upload.

### 7. Pastikan ada ETH Base buat gas

Saldo wallet harus ada sedikit ETH di Base buat revoke allowance — fee-nya sangat murah, isi 0.001 ETH saja sudah cukup buat puluhan revoke. Khusus cabut delegasi, langkah ini bisa dilewati kalau kamu pakai mode sponsor (langkah 8).

### 8. (Opsional) Isi `sponsor.txt` — wallet rescue bayar cabut delegasi

```
nano sponsor.txt
```

Isi satu private key wallet LAIN yang ada ETH Base-nya. Kalau file ini terisi, gas cabut delegasi dibayar wallet sponsor itu; wallet utama saldo 0 pun bisa bersih delegasinya. Kosongkan / abaikan file ini kalau tidak pakai sponsor.

### 9. Jalankan

```
bash run.sh
```

## Cara Pakai

1. Tool konek ke RPC Base, menampilkan alamat wallet + saldo gas. Cek alamatnya benar-benar wallet kamu.
2. Tool menampilkan status delegasi: `TERDELEGASI ke ...` (akan dicabut) atau polos.
3. Tool mencari allowance aktif lewat Blockscout + scan log Approval, lalu memverifikasi satu-satu on-chain — yang tampil hanya yang allowance-nya benar-benar masih di atas 0.
4. Tool menampilkan rencana + estimasi fee. Ketik persis **`REVOKE`** (huruf besar) untuk eksekusi semua. Selain kata itu, tidak ada transaksi yang dikirim.
5. Eksekusi berurutan: cabut delegasi dulu (transaksi tipe-4 berisi authorization ke alamat nol, dibayar wallet sendiri), lalu `approve(spender, 0)` untuk tiap allowance. Setiap langkah diverifikasi ulang.
6. **Verifikasi:** jalankan lagi `bash run.sh` — wallet yang berhasil harus tampil bersih semua.

## File di Repo Ini

| File | Fungsi |
|---|---|
| `revoke_base_all.py` | Script utama (satu file, tanpa dependensi) |
| `privatekey.txt` | Private key kamu (template — isi sendiri di HP) |
| `sponsor.txt` | (Opsional) Private key wallet rescue yang bayar gas cabut delegasi |
| `install.sh` | Install Python + selftest, sekali jalan |
| `run.sh` | Jalanin tool |
| `PANDUAN.md` | Panduan lengkap (termasuk troubleshooting) |
| `Panduan-Revoke-Base-All.pdf` | Panduan yang sama dalam bentuk PDF |

## Troubleshooting

- **Saldo gas 0** — isi ETH Base dulu sedikit, revoke apa pun butuh gas.
- **Di rencana tertulis "gas dibayar WALLET SENDIRI" padahal mau pakai sponsor** — mode sponsor tidak aktif: `sponsor.txt` belum diisi key valid, atau kamu masih pakai versi tool sebelum ada sponsor. Ambil versi terbaru (`git pull` / clone ulang), isi `sponsor.txt`, jalankan lagi. Versi terbaru berhenti sendiri sebelum eksekusi kalau pembayar gas saldonya 0.
- **Allowance tidak muncul padahal yakin ada** — sumber daftarnya Blockscout + scan log; RPC publik kadang menolak scan log lebar dan Blockscout bisa saja belum indeks. Coba jalankan lagi nanti, atau revoke manual lewat revoke.cash dengan wallet yang sama.
- **Transaksi gagal** — biasanya gas/saldo; jalankan lagi dan baca pesan errornya.
- **Gagal konek ke RPC** — cek koneksi internet, jalankan lagi; tool otomatis mencoba RPC Base cadangan.

## Batasan

- Khusus Base dan khusus satu wallet (baris key pertama di `privatekey.txt`).
- Allowance yang dicari: ERC-20 saja (bukan approval NFT / Permit2). Scan log menjangkau 100.000 blok ke belakang; approval yang jauh lebih tua mengandalkan data Blockscout.
- Cabut delegasi bisa self-sponsored (bayar sendiri) atau dibayari wallet sponsor milikmu sendiri lewat `sponsor.txt` — tidak ada paymaster pihak ketiga.

---

# 🇬🇧 English

One simple tool for **Base (chainId 8453)** and **one wallet**, running in **Termux** (Android), doing two things in a single run:

1. **Revoke the EIP-7702 delegation** (if the wallet is delegated)
2. **Revoke all active ERC-20 token allowances** (set to 0)

- **Zero dependencies** — Python standard library only (keccak-256, ECDSA secp256k1, RLP, and transaction signing are implemented inside the script), so **no `pip install` needed**
- **No chain config** — Base and its RPCs are baked into the script; you only fill in your private key in `privatekey.txt`
- **Sponsor mode (optional)** — the delegation revoke can be paid for by a separate rescue wallet via `sponsor.txt`: the main wallet only signs, so its delegation can be cleaned even with a 0 balance (allowances still pay their own gas — that's how `approve` works)
- **Safe** — no transaction is sent before you type `REVOKE`; allowances are discovered via Blockscout + an Approval log scan, then **every candidate is verified on-chain** (`allowance()`) before being revoked; every transaction is re-verified after confirmation
- **Tiny fees** — Base gas is very cheap: a delegation revoke costs ≈ 0.0000006 ETH, each allowance revoke ≈ 0.0000004 ETH (depending on gas prices at execution time)

> This tool combines two different things — an EIP-7702 delegation and ERC-20 allowances — and cleans both in one run.

## Web version (no install, no clone)

Open **[jemboods.github.io/revoke-base-all](https://jemboods.github.io/revoke-base-all/)** in your wallet's browser (MetaMask / Rabby / Coinbase Wallet), connect your wallet, then revoke the delegation + allowances right there. It never asks for a private key — every signature happens in your wallet. The Termux version below remains for those who prefer a script (or whose wallet doesn't support 7702 authorization signing on the web yet).

## Installation in Termux

### 1. Install Termux

Install Termux from its official sources (not the Play Store — the Play Store version is unmaintained):

- Official website: [termux.dev](https://termux.dev/en/)
- F-Droid: [f-droid.org/en/packages/com.termux](https://f-droid.org/en/packages/com.termux/)
- GitHub (official APK): [github.com/termux/termux-app/releases](https://github.com/termux/termux-app/releases)

### 2. Open Termux and update its packages first (from absolute zero)

As soon as Termux opens for the first time, run these one by one:

```
pkg update -y
```

```
pkg upgrade -y
```

If a question pops up along the way (Y/n or a configuration file choice), just press Enter / keep the default.

Note: `pkg` is Termux's wrapper around `apt`, so these are the same as `apt update` and `apt upgrade`. Use one or the other — the result is identical.

### 3. Install the required packages

```
pkg install -y python git nano unzip
```

- `python` — runs the tool
- `git` — clones this repository
- `nano` — edits `privatekey.txt`
- `unzip` — extracts the ZIP file (if you use the ZIP method in the next step)

### 4. Get the tool

Clone from GitHub, directly in Termux:

```
git clone https://github.com/jemboods/revoke-base-all.git
```

```
cd revoke-base-all
```

Or, if you received the ZIP file: unzip it into your Downloads folder, then in Termux:

```
termux-setup-storage
```

```
cd ~/storage/downloads/revoke-base-all
```

### 5. Run the install script (once)

```
bash install.sh
```

This installs Python (if missing) and runs the tool's internal test. If you see `SELFTEST OK`, the tool is healthy — the test cryptographically verifies the keccak implementation, the EIP-7702 authorization signature, and the type-4 transaction signature (via ecrecover).

### 6. Fill in `privatekey.txt`

```
nano privatekey.txt
```

Delete the comment lines, then put the **one** private key of the wallet you want to clean. Save: `Ctrl+X`, `Y`, Enter.

> ⚠️ **WARNING:** this file is your wallet key. Fill it in only on your own phone. Never send this file or its contents to anyone via chat, email, or cloud storage. Never screenshot it. The `privatekey.txt` in this repository contains example comments only — no real key is ever uploaded.

### 7. Make sure the wallet has Base ETH for gas

The wallet needs a little ETH on Base for the allowance revokes — fees are tiny, 0.001 ETH is enough for dozens of revokes. For the delegation revoke alone, you can skip this if you use sponsor mode (step 8).

### 8. (Optional) Fill in `sponsor.txt` — a rescue wallet pays for the delegation revoke

```
nano sponsor.txt
```

Put one private key of a DIFFERENT wallet that holds Base ETH. If this file is filled in, that sponsor wallet pays the gas for the delegation revoke; the main wallet's delegation can be cleaned even with a 0 balance. Leave the file empty / ignore it if you don't use a sponsor.

### 9. Run it

```
bash run.sh
```

## Usage

1. The tool connects to a Base RPC and shows the wallet address + gas balance. Check the address is really yours.
2. It shows the delegation status: delegated (will be revoked) or plain.
3. It discovers active allowances via Blockscout + an Approval log scan, then verifies each one on-chain — only allowances actually above 0 are listed.
4. It shows the plan + a fee estimate. Type exactly **`REVOKE`** (uppercase) to execute everything. Anything else sends nothing.
5. Execution runs in order: first the delegation revoke (a type-4 transaction with an authorization to the zero address, paid by the wallet itself), then `approve(spender, 0)` for each allowance. Every step is re-verified.
6. **Verify:** run `bash run.sh` again — a successfully cleaned wallet should show as fully clean.

## Files in This Repository

| File | Purpose |
|---|---|
| `revoke_base_all.py` | Main script (single file, no dependencies) |
| `privatekey.txt` | Your private key (template — fill it in on your phone) |
| `sponsor.txt` | (Optional) Private key of the rescue wallet paying for the delegation revoke |
| `install.sh` | Installs Python + runs the selftest, one time |
| `run.sh` | Runs the tool |
| `PANDUAN.md` | Full guide (including troubleshooting) |
| `Panduan-Revoke-Base-All.pdf` | The same guide as a PDF |

## Troubleshooting

- **Gas balance 0** — top up a little Base ETH first; every revoke needs gas.
- **The plan says "gas paid by OWN WALLET" although you wanted a sponsor** — sponsor mode is not active: `sponsor.txt` has no valid key yet, or you're still on the pre-sponsor version of the tool. Get the latest version (`git pull` / re-clone), fill in `sponsor.txt`, run again. The latest version also stops before executing when the gas payer's balance is 0.
- **An allowance you expect doesn't show up** — the list comes from Blockscout + a log scan; public RPCs sometimes reject wide log scans and Blockscout may not have indexed it yet. Try again later, or revoke manually via revoke.cash with the same wallet.
- **Transaction fails** — usually gas/balance; run again and read the error message.
- **Cannot connect to the RPC** — check your internet connection and run again; the tool automatically tries a fallback Base RPC.

## Limitations

- Base only, one wallet only (the first key line in `privatekey.txt`).
- Allowances covered: ERC-20 only (not NFT approvals / Permit2). The log scan reaches back 100,000 blocks; older approvals rely on Blockscout data.
- The delegation revoke is either self-sponsored (pay yourself) or paid by your own sponsor wallet via `sponsor.txt` — there is no third-party paymaster.
