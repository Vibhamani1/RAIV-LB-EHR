"""LB-EHR implementation with corrected Keccak padding and independent reference cross-checks.
Research only; not production cryptography. Original source: lbehr(3).py.
"""
import importlib.util
from pathlib import Path

_spec = importlib.util.spec_from_file_location('lbehr_original', Path(__file__).with_name('lbehr(3).py'))
_original = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_original)

canonical = _original.canonical
make_records = _original.make_records
keccak_f400 = _original.keccak_f400


def keccak400_digest(message: bytes) -> bytes:
    """Keccak-f[400], rate=18 bytes, 128-bit output, suffix 0x01.
    XOR suffix into the current byte and 0x80 into the final rate byte.
    This correctly handles rate-1-byte messages (0x81 in one byte).
    """
    rate = 18
    padded = bytearray(message)
    padded.extend(b'\x00' * (rate - len(message) % rate))
    padded[len(message)] ^= 0x01
    padded[-1] ^= 0x80
    state = bytearray(50)
    for offset in range(0, len(padded), rate):
        for i, v in enumerate(padded[offset:offset + rate]):
            state[i] ^= v
        state = keccak_f400(state)
    return bytes(state[:16])


def digest(data, algorithm):
    if algorithm == 'keccak400':
        return keccak400_digest(data).hex()
    if algorithm == 'sha3_256':
        import hashlib
        return hashlib.sha3_256(data).hexdigest()
    raise ValueError(algorithm)


def make_chain(records, algorithm):
    chain = []
    previous = '0' * (32 if algorithm == 'keccak400' else 64)
    for i in range(0, len(records), 2):
        entries = [{'record_id': r['record_id'], 'record_hash': digest(canonical(r), algorithm)} for r in records[i:i+2]]
        block = {'index': len(chain), 'previous_hash': previous, 'entries': entries}
        block['hash'] = digest(canonical(block), algorithm)
        chain.append(block)
        previous = block['hash']
    return chain


def verify_chain(chain, records, algorithm, checkpoint=None):
    lookup = {r['record_id']: r for r in records}
    previous = '0' * (32 if algorithm == 'keccak400' else 64)
    if not chain:
        return False
    for i, block in enumerate(chain):
        if block['index'] != i or block['previous_hash'] != previous:
            return False
        content = {k: v for k, v in block.items() if k != 'hash'}
        if digest(canonical(content), algorithm) != block['hash']:
            return False
        for entry in block['entries']:
            record = lookup.get(entry['record_id'])
            if record is None or digest(canonical(record), algorithm) != entry['record_hash']:
                return False
        previous = block['hash']
    return checkpoint is None or chain[-1]['hash'] == checkpoint


def reference_permutation(state):
    """Separately written flat-lane Keccak-f[400] reference for differential tests.
    Not an external certified known-answer vector.
    """
    a = [int.from_bytes(state[2*i:2*i+2], 'little') for i in range(25)]
    offsets = ((0,36,3,41,18),(1,44,10,45,2),(62,6,43,15,61),(28,55,25,21,56),(27,20,39,8,14))
    def rot(v,n):
        n %= 16
        return ((v << n) | (v >> (16-n))) & 0xffff if n else v
    lfsr = 1
    for _ in range(20):
        c = [0]*5
        for x in range(5):
            for y in range(5): c[x] ^= a[x+5*y]
        for x in range(5):
            d = c[(x-1)%5] ^ rot(c[(x+1)%5],1)
            for y in range(5): a[x+5*y] ^= d
        b = [0]*25
        for x in range(5):
            for y in range(5): b[y+5*((2*x+3*y)%5)] = rot(a[x+5*y], offsets[x][y])
        for x in range(5):
            for y in range(5): a[x+5*y] = b[x+5*y] ^ ((~b[(x+1)%5+5*y]) & b[(x+2)%5+5*y]) & 0xffff
        rc = 0
        for j in range(7):
            bit = lfsr & 1
            lfsr = ((lfsr << 1) ^ (0x71 if lfsr & 0x80 else 0)) & 255
            if bit and (1 << j)-1 < 16: rc ^= 1 << ((1 << j)-1)
        a[0] ^= rc
    return b''.join(v.to_bytes(2,'little') for v in a)


def reference_digest(message):
    rate = 18
    data = bytearray(message) + b'\x00' * (rate - len(message)%rate)
    data[len(message)] ^= 1
    data[-1] ^= 128
    state = bytearray(50)
    for off in range(0,len(data),rate):
        for j in range(rate): state[j] ^= data[off+j]
        state = bytearray(reference_permutation(state))
    return bytes(state[:16])


def run_validation():
    import random
    rng = random.Random(42)
    states = [bytes(50), bytes(range(50))] + [rng.randbytes(50) for _ in range(20)]
    for state in states:
        assert bytes(keccak_f400(state)) == reference_permutation(state), 'Permutation mismatch'
    lengths = [0,1,16,17,18,19,35,36,37,53,54,55,72,100,256]
    for n in lengths:
        message = rng.randbytes(n)
        assert keccak400_digest(message) == reference_digest(message), f'Sponge mismatch at {n} bytes'
    records = make_records(8,42)
    for algorithm in ('keccak400','sha3_256'):
        chain = make_chain(records,algorithm)
        assert verify_chain(chain,records,algorithm)
        chain[0]['entries'][0]['record_hash'] = '0'*len(chain[0]['entries'][0]['record_hash'])
        assert not verify_chain(chain,records,algorithm)
    return {'status':'passed','permutation_states':len(states),'message_lengths':lengths,
            'scope':'differential tests against separately implemented reference; external known-answer validation still required'}

if __name__ == '__main__':
    import json
    print(json.dumps(run_validation(),indent=2))
