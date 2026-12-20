"""
FEC Decoding: Viterbi (convolutional), Reed-Solomon, LDPC stub.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import numpy as np


@dataclass
class FECResult:
    scheme: str
    decoded_bits: np.ndarray
    input_bit_count: int
    output_bit_count: int
    bit_error_rate: float
    corrections_made: int
    decode_success: bool
    notes: str


def fec_decode(
    bits: np.ndarray,
    scheme: str,
    constraint_length: int = 7,
    polynomials: Optional[list[int]] = None,
    rs_n: int = 255,
    rs_k: int = 223,
    progress_cb=None,
) -> FECResult:
    """
    Top-level FEC decoder dispatcher.
    scheme: viterbi | reed_solomon | ldpc
    """
    def _cb(p, m):
        if progress_cb: progress_cb(p, m)

    bits = np.asarray(bits, dtype=np.int8)
    # None-safe defaults (API payloads may send explicit nulls)
    constraint_length = constraint_length or 7
    rs_n = rs_n or 255
    rs_k = rs_k or 223
    _cb(10, f"Starting {scheme} FEC decode…")

    if scheme == "viterbi":
        result = _viterbi_decode(bits, constraint_length, polynomials, _cb)
    elif scheme == "reed_solomon":
        result = _reed_solomon_decode(bits, rs_n, rs_k, _cb)
    elif scheme == "ldpc":
        result = _ldpc_decode(bits, _cb)
    else:
        raise ValueError(f"Unknown FEC scheme: {scheme}")

    _cb(100, "FEC decode complete")
    return result


def fec_encode(
    bits: np.ndarray,
    scheme: str,
    constraint_length: int = 7,
    polynomials: Optional[list[int]] = None,
    rs_n: int = 255,
    rs_k: int = 223,
) -> np.ndarray:
    """Encode bits with the given FEC scheme (inverse of fec_decode)."""
    bits = np.asarray(bits, dtype=np.int8)
    if scheme in ("none", "", None):
        return bits.copy()
    if scheme == "viterbi":
        return _viterbi_encode(bits, constraint_length, polynomials)
    if scheme == "reed_solomon":
        return _reed_solomon_encode(bits, rs_n, rs_k)
    if scheme == "ldpc":
        return bits.copy()
    raise ValueError(f"Unknown FEC scheme: {scheme}")


def _viterbi_encode(bits: np.ndarray, constraint_length: int, polynomials: Optional[list[int]]) -> np.ndarray:
    from commpy.channelcoding import Trellis, conv_encode
    poly = polynomials or [0o171, 0o133]
    trellis = Trellis(memory=np.array([constraint_length - 1]), g_matrix=np.array([poly]))
    encoded = conv_encode(np.asarray(bits, dtype=int), trellis)
    return np.asarray(encoded, dtype=np.int8)


def _reed_solomon_encode(bits: np.ndarray, n: int, k: int) -> np.ndarray:
    import reedsolo
    pad = (8 - len(bits) % 8) % 8
    padded = np.concatenate([bits, np.zeros(pad, dtype=np.int8)])
    byte_arr = np.packbits(padded.astype(np.uint8))
    rs = reedsolo.RSCodec(n - k)
    encoded = rs.encode(bytearray(byte_arr.tobytes()))
    return np.unpackbits(np.frombuffer(bytes(encoded), dtype=np.uint8)).astype(np.int8)


# ─────────────────────────────────────────────────────────────────────────────
# Viterbi decoder (convolutional code)
# ─────────────────────────────────────────────────────────────────────────────

def _viterbi_decode(bits: np.ndarray, constraint_length: int, polynomials: Optional[list[int]], _cb) -> FECResult:
    """
    Viterbi decoder using scikit-commpy if available,
    falling back to a simple 1/2-rate K=3 soft implementation.
    """
    _cb(30, "Running Viterbi algorithm…")

    try:
        from commpy.channelcoding import Trellis, viterbi_decode
        poly = polynomials or [0o171, 0o133]  # Standard NASA rate-1/2, K=7
        trellis = Trellis(
            memory=np.array([constraint_length - 1]),
            g_matrix=np.array([poly]),
        )
        # Hard-decision decode of hard bits (commpy expects {0,1} for 'hard')
        decoded = viterbi_decode(bits.astype(int), trellis,
                                 tb_depth=5 * constraint_length, decoding_type="hard")
        decoded_bits = np.array(decoded, dtype=np.int8)
        _cb(90, "Viterbi decode complete")

        # Meaningful quality metric: re-encode the message and compare to the
        # received encoded bits. Number of differing bits ~ corrections made.
        msg_len = max(0, len(decoded_bits) - (constraint_length - 1))
        try:
            reenc = _viterbi_encode(decoded_bits[:msg_len], constraint_length, poly)
            m = min(len(reenc), len(bits))
            corrections = int(np.sum(reenc[:m] != bits[:m]))
            ber = corrections / max(m, 1)
        except Exception:
            corrections, ber = 0, 0.0

        return FECResult(
            scheme="viterbi",
            decoded_bits=decoded_bits,
            input_bit_count=len(bits),
            output_bit_count=len(decoded_bits),
            bit_error_rate=float(ber),
            corrections_made=corrections,
            decode_success=ber < 0.15,
            notes=f"K={constraint_length}, polynomials={poly}",
        )
    except ImportError:
        _cb(50, "scikit-commpy not available, using soft-output fallback…")
        return _viterbi_fallback(bits, constraint_length)


def _viterbi_fallback(bits: np.ndarray, K: int) -> FECResult:
    """
    Simplified hard-decision Viterbi for rate-1/2, K=3 code (polys 5,7 in octal).
    Used when scikit-commpy is unavailable.
    """
    # Rate 1/2 K=3: g1=0b101=5, g2=0b111=7
    g1, g2 = 0b101, 0b111
    num_states = 2 ** (K - 1)
    n_pairs = len(bits) // 2

    path_metric = np.full(num_states, np.inf)
    path_metric[0] = 0.0
    survivors = np.zeros((n_pairs, num_states), dtype=np.int32)
    decisions = np.zeros((n_pairs, num_states), dtype=np.int8)

    for i in range(n_pairs):
        r0, r1 = bits[2*i], bits[2*i+1]
        new_metric = np.full(num_states, np.inf)
        for s in range(num_states):
            for inp in (0, 1):
                # Compute output bits
                reg = (inp << (K - 1)) | s
                o0 = bin(reg & g1).count('1') % 2
                o1 = bin(reg & g2).count('1') % 2
                branch = abs(r0 - o0) + abs(r1 - o1)
                next_s = (reg >> 1) & (num_states - 1)
                m = path_metric[s] + branch
                if m < new_metric[next_s]:
                    new_metric[next_s] = m
                    survivors[i, next_s] = s
                    decisions[i, next_s] = inp
        path_metric = new_metric

    # Traceback
    state = int(np.argmin(path_metric))
    decoded = np.zeros(n_pairs, dtype=np.int8)
    for i in range(n_pairs - 1, -1, -1):
        decoded[i] = decisions[i, state]
        state = survivors[i, state]

    ber = float(np.mean(decoded != bits[:n_pairs]))
    return FECResult(
        scheme="viterbi",
        decoded_bits=decoded,
        input_bit_count=len(bits),
        output_bit_count=len(decoded),
        bit_error_rate=ber,
        corrections_made=int(np.sum(decoded != bits[:n_pairs])),
        decode_success=ber < 0.15,
        notes=f"Fallback hard-decision Viterbi K={K}",
    )


# ─────────────────────────────────────────────────────────────────────────────
# Reed-Solomon decoder
# ─────────────────────────────────────────────────────────────────────────────

def _reed_solomon_decode(bits: np.ndarray, n: int, k: int, _cb) -> FECResult:
    """Reed-Solomon decoder using the `reedsolo` library."""
    _cb(30, "Packing bits into bytes…")

    # Pack bits into bytes
    # Pad to byte boundary
    pad = (8 - len(bits) % 8) % 8
    padded = np.concatenate([bits, np.zeros(pad, dtype=np.int8)])
    byte_arr = np.packbits(padded.astype(np.uint8))

    _cb(50, "Running Reed-Solomon decode…")
    try:
        import reedsolo
        t = (n - k) // 2  # Max correctable symbol errors
        rs = reedsolo.RSCodec(n - k)
        # Encode expects bytearray
        encoded_bytes = bytearray(byte_arr.tobytes())
        try:
            decoded_msg, _, errata = rs.decode(encoded_bytes)
            decoded_bytes = bytes(decoded_msg)
            decoded_bits = np.unpackbits(np.frombuffer(decoded_bytes, dtype=np.uint8)).astype(np.int8)
            corrections = len(errata)
            _cb(90, f"RS decode: {corrections} symbol corrections")
            ber = corrections / max(len(byte_arr), 1) / 8
            return FECResult(
                scheme="reed_solomon",
                decoded_bits=decoded_bits,
                input_bit_count=len(bits),
                output_bit_count=len(decoded_bits),
                bit_error_rate=ber,
                corrections_made=corrections,
                decode_success=True,
                notes=f"RS({n},{k}) — {corrections} symbol errors corrected",
            )
        except reedsolo.ReedSolomonError as e:
            _cb(90, "RS decode failed — too many errors")
            return FECResult(
                scheme="reed_solomon",
                decoded_bits=bits.copy(),
                input_bit_count=len(bits),
                output_bit_count=len(bits),
                bit_error_rate=1.0,
                corrections_made=0,
                decode_success=False,
                notes=f"RS({n},{k}) decode failed: {e}",
            )
    except ImportError:
        _cb(90, "reedsolo not installed — returning input unchanged")
        return FECResult(
            scheme="reed_solomon",
            decoded_bits=bits.copy(),
            input_bit_count=len(bits),
            output_bit_count=len(bits),
            bit_error_rate=0.0,
            corrections_made=0,
            decode_success=False,
            notes="reedsolo library not installed. Install with: pip install reedsolo",
        )


# ─────────────────────────────────────────────────────────────────────────────
# LDPC stub
# ─────────────────────────────────────────────────────────────────────────────

def _ldpc_decode(bits: np.ndarray, _cb) -> FECResult:
    """
    LDPC stub — returns input bits unchanged with a note.
    Full belief-propagation LDPC requires parity check matrix definition.
    """
    _cb(50, "LDPC: belief propagation not yet implemented")
    return FECResult(
        scheme="ldpc",
        decoded_bits=bits.copy(),
        input_bit_count=len(bits),
        output_bit_count=len(bits),
        bit_error_rate=0.0,
        corrections_made=0,
        decode_success=False,
        notes="LDPC belief propagation requires a parity-check matrix. Provide H matrix for full decode.",
    )
