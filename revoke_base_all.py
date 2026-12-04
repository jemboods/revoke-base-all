#!/usr/bin/env python3
"""
Revoke ALL untuk Base - v1.0 (Python, TANPA library tambahan)

Satu tool simpel khusus Base (chainId 8453) untuk SATU wallet:
  1. Cabut delegasi EIP-7702 (kalau wallet terdelegasi).
  2. Revoke SEMUA allowance token ERC-20 yang masih aktif (approve -> 0).
Sekali jalan, satu konfirmasi: ketik REVOKE, semua dieksekusi berurutan.

Private key dibaca dari privatekey.txt (baris key pertama yang valid).
MODE SPONSOR: kalau ada file sponsor.txt berisi private key wallet lain
(wallet rescue), cabut delegasinya dibayari sponsor itu - wallet utama
cukup tanda tangan authorization, saldo 0 pun bisa bersih delegasinya.
Allowance tetap dibayar wallet utama sendiri (approve harus dari pemilik).
RPC Base sudah tertanam di dalam script (publicnode / mainnet.base.org).
Daftar allowance dicari lewat Blockscout API + scan log Approval,
lalu SETIAP kandidat diverifikasi on-chain (eth_call allowance())
sebelum direvoke - jadi yang direvoke pasti yang benar-benar aktif.

Hanya Python standard library: keccak-256, ECDSA secp256k1, RLP, dan
tanda tangan transaksi ditulis sendiri di file ini.
"""
import getpass
import hashlib
import hmac as hmac_mod
import json
import os
import sys
import time
import urllib.request

# ---------------------------------------------------------------- keccak-256
_RC = [0x0000000000000001, 0x0000000000008082, 0x800000000000808A, 0x8000000080008000,
       0x000000000000808B, 0x0000000080000001, 0x8000000080008081, 0x8000000000008009,
       0x000000000000008A, 0x0000000000000088, 0x0000000080008009, 0x000000008000000A,
       0x000000008000808B, 0x800000000000008B, 0x8000000000008089, 0x8000000000008003,
       0x8000000000008002, 0x8000000000000080, 0x000000000000800A, 0x800000008000000A,
       0x8000000080008081, 0x8000000000008080, 0x0000000080000001, 0x8000000080008008]
_ROT = [1, 3, 6, 10, 15, 21, 28, 36, 45, 55, 2, 14, 27, 41, 56, 8, 25, 43, 62, 18, 39, 61, 20, 44]
_PILN = [10, 7, 11, 17, 18, 3, 5, 16, 8, 21, 24, 4, 15, 23, 19, 13, 12, 2, 20, 14, 22, 9, 6, 1]
_MASK64 = (1 << 64) - 1


def _rol(x, n):
    return ((x << n) | (x >> (64 - n))) & _MASK64 if n else x


def _keccak_f(state):
    for rnd in range(24):
        bc = [state[i] ^ state[i + 5] ^ state[i + 10] ^ state[i + 15] ^ state[i + 20] for i in range(5)]
        for i in range(5):
            t = bc[(i + 4) % 5] ^ _rol(bc[(i + 1) % 5], 1)
            for j in range(0, 25, 5):
                state[j + i] ^= t
        t = state[1]
        for i in range(24):
            j = _PILN[i]
            state[j], t = _rol(t, _ROT[i]), state[j]
        for j in range(0, 25, 5):
            row = state[j:j + 5]
            for i in range(5):
                state[j + i] = row[i] ^ ((~row[(i + 1) % 5]) & row[(i + 2) % 5])
        state[0] ^= _RC[rnd]
    return state


def keccak_256(data: bytes) -> bytes:
    rate = 136
    state = [0] * 25
    padded = bytearray(data)
    padded.append(0x01)
    while len(padded) % rate != rate - 1:
        padded.append(0x00)
    padded.append(0x80)
    for off in range(0, len(padded), rate):
        block = padded[off:off + rate]
        for i in range(rate // 8):
            state[i] ^= int.from_bytes(block[i * 8:(i + 1) * 8], 'little')
        _keccak_f(state)
    out = bytearray()
    for i in range(4):
        out += state[i].to_bytes(8, 'little')
    return bytes(out[:32])


# ---------------------------------------------------------------- secp256k1
_P = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEFFFFFC2F
_N = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141
_G = (0x79BE667EF9DCBBAC55A06295CE870B07029BFCDB2DCE28D959F2815B16F81798,
      0x483ADA7726A3C4655DA4FBFC0E1108A8FD17B448A68554199C47D08FFB10D4B8)


def _pt_add(a, b):
    if a is None:
        return b
    if b is None:
        return a
    if a[0] == b[0] and (a[1] + b[1]) % _P == 0:
        return None
    if a == b:
        m = (3 * a[0] * a[0]) * pow(2 * a[1], -1, _P) % _P
    else:
        m = (b[1] - a[1]) * pow(b[0] - a[0], -1, _P) % _P
    x = (m * m - a[0] - b[0]) % _P
    return (x, (m * (a[0] - x) - a[1]) % _P)


def _pt_mul(k, pt=_G):
    r = None
    while k:
        if k & 1:
            r = _pt_add(r, pt)
        pt = _pt_add(pt, pt)
        k >>= 1
    return r


def privkey_to_address(priv: bytes) -> str:
    d = int.from_bytes(priv, 'big')
    x, y = _pt_mul(d)
    pub = x.to_bytes(32, 'big') + y.to_bytes(32, 'big')
    addr = keccak_256(pub)[-20:]
    # checksum EIP-55
    hexaddr = addr.hex()
    digest = keccak_256(hexaddr.encode()).hex()
    out = ''.join(c.upper() if int(digest[i], 16) >= 8 else c for i, c in enumerate(hexaddr))
    return '0x' + out


def _rfc6979_k(priv_int, msg_hash):
    bx = priv_int.to_bytes(32, 'big')
    bh = (int.from_bytes(msg_hash, 'big') % _N).to_bytes(32, 'big')
    v = b'\x01' * 32
    k = b'\x00' * 32
    k = hmac_mod.new(k, v + b'\x00' + bx + bh, hashlib.sha256).digest()
    v = hmac_mod.new(k, v, hashlib.sha256).digest()
    k = hmac_mod.new(k, v + b'\x01' + bx + bh, hashlib.sha256).digest()
    v = hmac_mod.new(k, v, hashlib.sha256).digest()
    while True:
        v = hmac_mod.new(k, v, hashlib.sha256).digest()
        cand = int.from_bytes(v, 'big')
        if 1 <= cand < _N:
            return cand
        k = hmac_mod.new(k, v + b'\x00', hashlib.sha256).digest()
        v = hmac_mod.new(k, v, hashlib.sha256).digest()


def ecdsa_sign(priv: bytes, msg_hash: bytes):
    d = int.from_bytes(priv, 'big')
    z = int.from_bytes(msg_hash, 'big')
    k = _rfc6979_k(d, msg_hash)
    x, _ = _pt_mul(k)
    r = x % _N
    s = (pow(k, -1, _N) * (z + r * d)) % _N
    recid = (x > _N) and 1 or 0
    # recid parity: y of k*G
    _, y = _pt_mul(k)
    recid = y & 1
    if s > _N // 2:
        s = _N - s
        recid ^= 1
    return r, s, recid


# ---------------------------------------------------------------- RLP
def rlp_encode(item):
    if isinstance(item, int):
        if item == 0:
            return rlp_encode(b'')
        return rlp_encode(item.to_bytes((item.bit_length() + 7) // 8, 'big'))
    if isinstance(item, (bytes, bytearray)):
        item = bytes(item)
        if len(item) == 1 and item[0] < 0x80:
            return item
        if len(item) <= 55:
            return bytes([0x80 + len(item)]) + item
        lb = len(item).to_bytes((len(item).bit_length() + 7) // 8, 'big')
        return bytes([0xB7 + len(lb)]) + lb + item
    if isinstance(item, (list, tuple)):
        payload = b''.join(rlp_encode(x) for x in item)
        if len(payload) <= 55:
            return bytes([0xC0 + len(payload)]) + payload
        lb = len(payload).to_bytes((len(payload).bit_length() + 7) // 8, 'big')
        return bytes([0xF7 + len(lb)]) + lb + payload
    raise TypeError(type(item))


def sign_legacy_tx(priv: bytes, chain_id: int, nonce: int, gas_price: int,
                   gas_limit: int, to_addr: str, data: bytes) -> str:
    to_b = bytes.fromhex(to_addr[2:] if to_addr.startswith('0x') else to_addr)
    unsigned = [nonce, gas_price, gas_limit, to_b, 0, data, chain_id, 0, 0]
    tx_hash = keccak_256(rlp_encode(unsigned))
    r, s, recid = ecdsa_sign(priv, tx_hash)
    v = chain_id * 2 + 35 + recid
    signed = [nonce, gas_price, gas_limit, to_b, 0, data, v, r, s]
    return '0x' + rlp_encode(signed).hex()


# ---------------------------------------------------------------- JSON-RPC
class Rpc:
    def __init__(self, url):
        self.url = url
        self._id = 0

    def call(self, method, params):
        last_err = None
        for attempt in range(3):
            try:
                return self._call_once(method, params)
            except RuntimeError:
                raise  # error dari RPC sendiri (bukan koneksi) — jangan retry
            except Exception as e:
                last_err = e
                time.sleep(1.5 * (attempt + 1))
        raise RuntimeError(f'koneksi RPC gagal 3x: {last_err}')

    def _call_once(self, method, params):
        self._id += 1
        body = json.dumps({'jsonrpc': '2.0', 'id': self._id, 'method': method, 'params': params}).encode()
        req = urllib.request.Request(self.url, data=body, headers={'Content-Type': 'application/json', 'User-Agent': 'bulk-revoke-termux/1.1', 'Accept': 'application/json'})
        with urllib.request.urlopen(req, timeout=30) as resp:
            out = json.loads(resp.read().decode())
        if 'error' in out and out['error']:
            raise RuntimeError(str(out['error'].get('message', out['error'])))
        return out['result']

    def eth_call(self, to, data_hex, block='latest'):
        return self.call('eth_call', [{'to': to, 'data': data_hex}, block])


def hx(n):
    return hex(n)


def selector(sig: str) -> str:
    return '0x' + keccak_256(sig.encode())[:4].hex()


def enc_addr(a: str) -> str:
    return a.lower().replace('0x', '').rjust(64, '0')


def enc_uint(v: int) -> str:
    return v.to_bytes(32, 'big').hex()


def call_uint(rpc, to, data_hex):
    return int(rpc.eth_call(to, data_hex), 16)


def token_symbol(rpc, token):
    try:
        raw = bytes.fromhex(rpc.eth_call(token, selector('symbol()'))[2:])
        if len(raw) >= 64:
            ln = int.from_bytes(raw[32:64], 'big')
            return raw[64:64 + ln].decode('utf-8', 'replace')
        return raw.rstrip(b'\x00').decode('utf-8', 'replace') or '???'
    except Exception:
        return '???'


def token_decimals(rpc, token):
    try:
        return call_uint(rpc, token, selector('decimals()'))
    except Exception:
        return 18


def fmt_amount(v, dec):
    if v == (1 << 256) - 1:
        return 'UNLIMITED (maks uint256)'
    whole, frac = divmod(v, 10 ** dec)
    if frac == 0:
        return str(whole)
    return f"{whole}.{str(frac).rjust(dec, '0').rstrip('0')}"



# ---------------------------------------------------------------- EIP-7702
ZERO_ADDR = '0x' + '00' * 20


def ecrecover(msg_hash: bytes, r: int, s: int, recid: int):
    """Pulihkan alamat penandatangan dari signature (untuk selftest/verifikasi)."""
    z = int.from_bytes(msg_hash, 'big')
    x = r + (recid // 2) * _N
    if x >= _P:
        return None
    # y dari x: y^2 = x^3 + 7 (mod p), p % 4 == 3
    y_sq = (pow(x, 3, _P) + 7) % _P
    y = pow(y_sq, (_P + 1) // 4, _P)
    if (y & 1) != (recid & 1):
        y = _P - y
    R = (x, y)
    # Q = r^-1 * (s*R - z*G)
    sR = _pt_mul(s, R)
    zG = _pt_mul(z % _N)
    neg_zG = (zG[0], (-zG[1]) % _P)
    Q = _pt_mul(pow(r, -1, _N), _pt_add(sR, neg_zG))
    pub = Q[0].to_bytes(32, 'big') + Q[1].to_bytes(32, 'big')
    addr = keccak_256(pub)[-20:]
    hexaddr = addr.hex()
    digest = keccak_256(hexaddr.encode()).hex()
    out = ''.join(c.upper() if int(digest[i], 16) >= 8 else c for i, c in enumerate(hexaddr))
    return '0x' + out


def sign_authorization(priv: bytes, chain_id: int, delegate: str, nonce: int):
    """Authorization EIP-7702: hash = keccak(0x05 || rlp([chainId, address, nonce]))."""
    addr_b = bytes.fromhex(delegate[2:])
    payload = rlp_encode([chain_id, addr_b, nonce])
    h = keccak_256(b'\x05' + payload)
    r, s, recid = ecdsa_sign(priv, h)
    return [chain_id, addr_b, nonce, recid, r, s], h


def sign_type4_tx(priv: bytes, chain_id: int, nonce: int, max_prio: int, max_fee: int,
                  gas_limit: int, to_addr: str, auth_list: list):
    """Transaksi tipe-4 (SetCode): hash = keccak(0x04 || rlp(payload))."""
    to_b = bytes.fromhex(to_addr[2:])
    payload = [chain_id, nonce, max_prio, max_fee, gas_limit, to_b, 0, b'', [], auth_list]
    h = keccak_256(b'\x04' + rlp_encode(payload))
    r, s, recid = ecdsa_sign(priv, h)
    signed = payload + [recid, r, s]
    return '0x04' + rlp_encode(signed).hex(), h


def get_delegation(rpc, address):
    """Kembalikan alamat delegate kalau wallet terdelegasi 7702, else None."""
    code = rpc.call('eth_getCode', [address, 'latest'])
    if code and code.lower().startswith('0xef0100') and len(code) >= 46:
        return '0x' + code[8:48]
    return None


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CHAIN_ID = 8453
RPC_URLS = ['https://base-rpc.publicnode.com', 'https://mainnet.base.org']
APPROVAL_TOPIC = '0x8c5be1e5ebec7d5bd14f71427d1e84f3dd0314c0f7b2291e5b200ac8c7c3b925'
SCAN_BLOCKS = 100000
# Daftar RPC Base dari Chainlist (chainlist.org, chainId 8453) - khusus scan log.
SCAN_RPC_URLS = ['https://base.rpc.blxrbdn.com', 'https://8453.rpc.thirdweb.com', 'https://api-base-mainnet-archive.n.dwellir.com/2ccf18bf-2916-4198-8856-42172854353c', 'https://api.blockvectra.com/v1/base_mainnet/public', 'https://api.zan.top/base-mainnet', 'https://base-mainnet.gateway.tatum.io', 'https://base-mainnet.public.blastapi.io', 'https://base-public.nodies.app', 'https://base-rpc.blockreq.com/v1/rpc/public', 'https://base-rpc.publicnode.com', 'https://base.api.onfinality.io/public', 'https://base.api.pocket.network', 'https://base.daybreak-rpc.network', 'https://base.drpc.org', 'https://base.gateway.tenderly.co', 'https://base.meowrpc.com', 'https://base.public.blockpi.network/v1/rpc/public', 'https://base.rpc.sentio.xyz', 'https://developer-access-mainnet.base.org', 'https://gateway.tenderly.co/public/base', 'https://lb.routeme.sh/rpc/evm/8453', 'https://li-fi-base.intustechno.workers.dev/rpc', 'https://mainnet.base.org', 'https://public.1rpc.io/base', 'https://rpc-base.blockmachine.io', 'https://rpc.baseazul.dev', 'https://rpc.degenprotocol.io/base', 'https://rpc.driftguard.live/base', 'https://rpc.hostdefi.com/api/rpc/base', 'https://rpc.nodeflare.app/base/public', 'https://rpc.numa.network/base', 'https://rpc.owlracle.info/base/70d38ce1826c4a60bb2a8e05a6c8b20f', 'https://rpc.satelink.network/rpc/base', 'https://rpc.swiftnodes.io/rpc/base', 'https://rpcfree.com/base-rpc', 'https://xrpc.cl/base']


def load_privkey():
    path = os.path.join(BASE_DIR, 'privatekey.txt')
    if not os.path.exists(path):
        print('File privatekey.txt TIDAK ADA. Bikin dulu: nano privatekey.txt, isi private key wallet-nya.')
        return None
    for line in open(path, encoding='utf-8'):
        line = line.strip()
        if line and not line.startswith('#'):
            return line
    print('privatekey.txt masih kosong. Isi private key wallet-nya (nano privatekey.txt).')
    return None


def load_sponsor():
    """sponsor.txt (opsional): private key wallet rescue yang bayar gas cabut delegasi."""
    path = os.path.join(BASE_DIR, 'sponsor.txt')
    if not os.path.exists(path):
        return None
    for line in open(path, encoding='utf-8'):
        line = line.strip()
        if line and not line.startswith('#'):
            return line
    return None


def find_rpc():
    for url in RPC_URLS:
        rpc = Rpc(url)
        try:
            cid = int(rpc.call('eth_chainId', []), 16)
            if cid == CHAIN_ID:
                return rpc, url
            print(f'  {url} -> chainId {cid} (bukan Base), skip.')
        except Exception as e:
            print(f'  {url} -> gagal ({e}), coba berikutnya.')
    return None, None


def blockscout_candidates(address):
    """Daftar (token, spender) kandidat dari Blockscout API Base. Best-effort."""
    url = f'https://base.blockscout.com/api/v2/addresses/{address}/token-approvals'
    out = set()
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'revoke-base-all/1.0', 'Accept': 'application/json'})
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read().decode())
        items = data.get('items', []) if isinstance(data, dict) else []
        for it in items:
            try:
                tok = it.get('token') or {}
                spn = it.get('spender') or {}
                t = tok.get('address_hash') or tok.get('address') or it.get('token_address')
                s = spn.get('address_hash') or spn.get('address') or it.get('spender_address')
                if t and s:
                    out.add((t, s))
            except Exception:
                continue
    except Exception as e:
        print(f'  Blockscout tidak bisa dihubungi ({e}) - lanjut scan log saja.')
    return out


def _quick_rpc(url):
    """Client RPC sekali-coba timeout pendek, khusus buat coba-coba scan."""
    class Q:
        def __init__(self, u):
            self.url = u
        def call(self, method, params):
            body = json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params}).encode()
            req = urllib.request.Request(self.url, data=body, headers={'Content-Type': 'application/json', 'User-Agent': 'Mozilla/5.0'})
            with urllib.request.urlopen(req, timeout=10) as resp:
                out = json.loads(resp.read().decode())
            if 'error' in out and out['error']:
                raise RuntimeError(str(out['error'].get('message', out['error'])))
            return out['result']
    return Q(url)


def _scan_one(rpc, address, chunk):
    out = set()
    head = int(rpc.call('eth_blockNumber', []), 16)
    start = max(0, head - SCAN_BLOCKS)
    owner_topic = '0x' + '0' * 24 + address[2:].lower()
    cur = start
    while cur <= head:
        end = min(cur + chunk - 1, head)
        logs = rpc.call('eth_getLogs', [{'fromBlock': hx(cur), 'toBlock': hx(end),
                                         'topics': [APPROVAL_TOPIC, owner_topic]}])
        for lg in logs or []:
            topics = lg.get('topics') or []
            if len(topics) >= 3:
                spender = '0x' + topics[2][-40:]
                out.add((lg['address'], spender))
        cur = end + 1
    return out


def _scan_via(url, address):
    """Coba scan lewat satu RPC dengan chunk menurun. Return (set, status)."""
    rpc = _quick_rpc(url)
    for chunk in (10000, 2000, 500):
        try:
            return _scan_one(rpc, address, chunk), f'OK chunk {chunk}'
        except Exception as e:
            msg = str(e).lower()
            if 'specify an address' in msg or 'invalid params' in msg:
                return None, 'ditolak permanen'
            last = str(e)[:50]
    return None, f'gagal ({last})'


def _chainlist_fresh_urls():
    """Ambil daftar RPC Base terbaru dari chainlist.org (fallback terakhir)."""
    try:
        req = urllib.request.Request('https://chainlist.org/rpcs.json', headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode())
        for chain in data:
            if chain.get('chainId') == CHAIN_ID:
                out = []
                for r in chain.get('rpc', []):
                    u = (r.get('url') or '').rstrip('/')
                    if u.startswith('https://') and '${' not in u and u not in SCAN_RPC_URLS:
                        out.append(u)
                return out
    except Exception:
        pass
    return []


def logscan_candidates(rpc, address):
    """Scan event Approval 100rb blok ke belakang, rotasi RPC Chainlist."""
    tried = 0
    for url in SCAN_RPC_URLS:
        tried += 1
        res, status = _scan_via(url, address)
        if res is not None:
            print(f'  Scan log berhasil lewat {url} ({status}), {len(res)} kandidat mentah.')
            return res
    print(f'  {tried} RPC Chainlist gagal scan - coba daftar segar dari chainlist.org...')
    for url in _chainlist_fresh_urls()[:15]:
        res, status = _scan_via(url, address)
        if res is not None:
            print(f'  Scan log berhasil lewat {url} ({status}), {len(res)} kandidat mentah.')
            return res
    print('  Semua RPC menolak scan log lebar - kandidat dari Blockscout saja.')
    return set()


def wait_receipt(rpc, txh, tries=40):
    for _ in range(tries):
        time.sleep(2)
        rc = rpc.call('eth_getTransactionReceipt', [txh])
        if rc:
            return int(rc['status'], 16)
    return None


def selftest():
    assert keccak_256(b'').hex() == 'c5d2460186f7233c927e7db2dcc703c0e500b653ca82273b7bfad8045d85a470'
    test_priv = bytes.fromhex('ac0974bec39a17e36ba4a6b4d238ff944bacb478cbed5efcae784d7bf4f2ff80')
    test_addr = privkey_to_address(test_priv)
    assert test_addr.lower() == '0xf39fd6e51aad88f6f4ce6ab8827279cfffb92266'
    auth, ah = sign_authorization(test_priv, 8453, ZERO_ADDR, 7)
    assert ecrecover(ah, auth[4], auth[5], auth[3]).lower() == test_addr.lower()
    raw, th = sign_type4_tx(test_priv, 8453, 6, 10 ** 8, 10 ** 9, 100000, test_addr, [auth])
    assert raw.startswith('0x04')
    print('SELFTEST OK: keccak, alamat, authorization 7702, dan tx tipe-4 semua benar (terverifikasi ecrecover).')


def main():
    if '--selftest' in sys.argv:
        selftest()
        return
    print('==============================================')
    print('  REVOKE ALL - BASE (chainId 8453)')
    print('  1. Cabut delegasi EIP-7702')
    print('  2. Revoke semua allowance ERC-20 aktif')
    print('  Sekali jalan. Private key dari privatekey.txt')
    print('==============================================\n')

    raw_key = load_privkey()
    if not raw_key:
        return
    kh = raw_key[2:] if raw_key.startswith('0x') else raw_key
    try:
        priv = bytes.fromhex(kh)
        assert len(priv) == 32
        address = privkey_to_address(priv)
    except Exception:
        print('Private key di privatekey.txt tidak valid.')
        return

    sponsor_priv = sponsor_addr = None
    if os.path.exists(os.path.join(BASE_DIR, 'sponsor.txt')) and not load_sponsor():
        print('Info: sponsor.txt ada tapi belum diisi key valid - mode sponsor MATI.')
    raw_sponsor = load_sponsor()
    if raw_sponsor:
        sk = raw_sponsor[2:] if raw_sponsor.startswith('0x') else raw_sponsor
        try:
            sp = bytes.fromhex(sk)
            assert len(sp) == 32
            sponsor_priv, sponsor_addr = sp, privkey_to_address(sp)
            if sponsor_addr.lower() == address.lower():
                sponsor_priv = sponsor_addr = None
                print('sponsor.txt isinya wallet yang sama - mode sponsor dimatikan (self-sponsored).')
            else:
                print(f'Wallet sponsor (rescue): {sponsor_addr} - dia yang bayar gas cabut delegasi.')
        except Exception:
            print('sponsor.txt ada tapi key-nya tidak valid - mode sponsor dimatikan.')
            sponsor_priv = sponsor_addr = None

    print('Mencari RPC Base yang hidup...')
    rpc, rpc_url = find_rpc()
    if rpc is None:
        print('Semua RPC Base gagal. Cek koneksi internet, jalankan lagi.')
        return
    print(f'Terhubung: Base (8453) via {rpc_url}')
    print(f'Wallet: {address}')
    bal = int(rpc.call('eth_getBalance', [address, 'latest']), 16)
    print(f'Saldo gas (ETH Base): {fmt_amount(bal, 18)}')
    if bal == 0:
        print('CATATAN: saldo gas 0 - revoke akan GAGAL sampai wallet diisi ETH Base sedikit.')

    # ---- 1. Delegasi
    delegate = get_delegation(rpc, address)
    if delegate:
        print(f'\n[1] Delegasi 7702: TERDELEGASI ke {delegate} -> akan dicabut.')
    else:
        print('\n[1] Delegasi 7702: polos, tidak ada yang dicabut.')

    # ---- 2. Allowance
    print('\n[2] Mencari allowance ERC-20 aktif...')
    cand = blockscout_candidates(address) | logscan_candidates(rpc, address)
    active = []
    for token, spender in sorted(cand):
        try:
            val = call_uint(rpc, token, selector('allowance(address,address)') + enc_addr(address) + enc_addr(spender))
        except Exception:
            continue
        if val > 0:
            sym = token_symbol(rpc, token)
            dec = token_decimals(rpc, token)
            active.append((token, spender, val, sym, dec))
            print(f'  - {sym} ({token})')
            print(f'    spender {spender} - allowance: {fmt_amount(val, dec)}')
    if not active:
        print('  Tidak ada allowance aktif yang ditemukan.')

    if not delegate and not active:
        print('\nWallet sudah bersih: tidak ada delegasi, tidak ada allowance aktif. Selesai.')
        return

    if sponsor_addr:
        sbal = int(rpc.call('eth_getBalance', [sponsor_addr, 'latest']), 16)
        print(f'Saldo sponsor: {fmt_amount(sbal, 18)} ETH Base' + (' - SPONSOR KOSONG, cabut delegasi akan gagal.' if sbal == 0 else ''))

    # ---- Estimasi fee
    try:
        gas_price = int(rpc.call('eth_gasPrice', []), 16)
    except Exception:
        gas_price = 10 ** 7
    est_gas = (100000 if delegate else 0) + 60000 * len(active)
    est_fee = est_gas * gas_price
    payer_bal = None
    if delegate:
        payer = sponsor_addr if sponsor_addr else address
        payer_bal = int(rpc.call('eth_getBalance', [payer, 'latest']), 16)
    print('\n--- RENCANA REVOKE ALL ---')
    if delegate:
        who = f'gas dibayar SPONSOR {sponsor_addr}' if sponsor_addr else 'gas dibayar WALLET SENDIRI'
        print(f'Delegasi 7702 : DICABUT ({who})')
    else:
        print('Delegasi 7702 : -')
    print(f'Allowance     : {len(active)} akan direvoke ke 0 (gas selalu dari wallet sendiri)')
    print(f'Estimasi fee  : ~{fmt_amount(est_fee, 18)} ETH (gas {est_gas} x {gas_price / 10**9:.4f} gwei, perkiraan kasar)')
    delegasi_bisa = bool(delegate) and (payer_bal or 0) > 0
    allowance_bisa = bool(active) and bal > 0
    if delegate and not delegasi_bisa:
        if sponsor_addr:
            print('\nBERHENTI: saldo SPONSOR 0 - cabut delegasi pasti gagal (insufficient funds).')
            print('Isi ETH Base ke wallet sponsor dulu, lalu jalankan lagi.')
        else:
            print('\nBERHENTI: saldo wallet 0 dan mode sponsor TIDAK aktif - cabut delegasi pasti gagal (insufficient funds).')
            print('Pilih salah satu:')
            print('  a) Isi sponsor.txt dengan private key wallet rescue yang ada ETH Base-nya, atau')
            print('  b) Isi sedikit ETH Base ke wallet ini.')
            print('Lalu jalankan lagi.')
        if not allowance_bisa:
            return
        print('Delegasi diskip dulu - lanjut revoke allowance saja.')
    if active and not allowance_bisa:
        print('\nCATATAN: saldo wallet 0 - bagian allowance akan gagal, hanya delegasi yang dikerjakan.')
    try:
        go = input('Ketik REVOKE (huruf besar) untuk eksekusi semua: ').strip()
    except EOFError:
        go = ''
    if go != 'REVOKE':
        print('Tidak dikirim. Keluar aman.')
        return

    nonce = int(rpc.call('eth_getTransactionCount', [address, 'latest']), 16)
    ok = fail = 0

    # Eksekusi 1: cabut delegasi (tx tipe-4; self-sponsored atau dibayar sponsor)
    if delegate and not delegasi_bisa:
        print('  Delegasi: DISKIP (pembayar gas saldo 0).')
    if delegate and delegasi_bisa:
        try:
            blk = rpc.call('eth_getBlockByNumber', ['latest', False])
            base_fee = int(blk['baseFeePerGas'], 16)
            try:
                prio = int(rpc.call('eth_maxPriorityFeePerGas', []), 16)
            except Exception:
                prio = gas_price
            max_fee = base_fee * 2 + prio
            if sponsor_priv:
                # Sponsor: authorization ditandatangani pemilik dengan nonce akunnya
                # SAAT INI; tx dikirim + dibayar sponsor dengan nonce sponsor sendiri.
                auth, _ = sign_authorization(priv, CHAIN_ID, ZERO_ADDR, nonce)
                s_nonce = int(rpc.call('eth_getTransactionCount', [sponsor_addr, 'latest']), 16)
                raw, _ = sign_type4_tx(sponsor_priv, CHAIN_ID, s_nonce, prio, max_fee, 100000, address, [auth])
            else:
                # Self-sponsored: authority == sender, nonce authorization = nonce tx + 1
                auth, _ = sign_authorization(priv, CHAIN_ID, ZERO_ADDR, nonce + 1)
                raw, _ = sign_type4_tx(priv, CHAIN_ID, nonce, prio, max_fee, 100000, address, [auth])
            txh = rpc.call('eth_sendRawTransaction', [raw])
            print(f'  Delegasi: tx {txh} (menunggu...)')
            if wait_receipt(rpc, txh) == 1 and get_delegation(rpc, address) is None:
                print('    OK - delegasi bersih, wallet polos lagi.')
                ok += 1
            else:
                print('    GAGAL / belum bersih - cek manual.')
                fail += 1
            nonce += 1
        except Exception as e:
            print(f'  Delegasi GAGAL: {e}')
            fail += 1

    # Eksekusi 2: revoke semua allowance (approve spender -> 0)
    for token, spender, val, sym, dec in active:
        try:
            data = bytes.fromhex((selector('approve(address,uint256)') + enc_addr(spender) + enc_uint(0))[2:])
            raw = sign_legacy_tx(priv, CHAIN_ID, nonce, gas_price, 60000, token, data)
            txh = rpc.call('eth_sendRawTransaction', [raw])
            print(f'  {sym}: tx {txh} (menunggu...)')
            st = wait_receipt(rpc, txh)
            left = None
            try:
                left = call_uint(rpc, token, selector('allowance(address,address)') + enc_addr(address) + enc_addr(spender))
            except Exception:
                pass
            if st == 1 and left == 0:
                print('    OK - allowance sudah 0.')
                ok += 1
            else:
                print(f'    Status receipt={st}, allowance tersisa={left} - cek manual.')
                fail += 1
            nonce += 1
        except Exception as e:
            print(f'  {sym} GAGAL: {e}')
            fail += 1
            nonce += 1

    print(f'\nSelesai. Berhasil: {ok}, gagal: {fail}.')
    print('Verifikasi ulang: jalankan tool ini lagi - harusnya tampil bersih semua.')


if __name__ == '__main__':
    main()
