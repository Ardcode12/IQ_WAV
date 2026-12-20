"""
Quick verification: runs the full demodulate → identify_fec_and_interleaving
pipeline on each generated FEC demo file, without needing the HTTP server.
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'backend'))

import numpy as np
from dsp.ingest import load_signal
from dsp.demodulators import demodulate
from dsp.signal_id import identify_fec_and_interleaving

FILES = [
    ("fec1_conv_K7_block8x8_BPSK.wav",        "convolutional", "block"),
    ("fec2_conv_K7_block16x8_BPSK.wav",        "convolutional", "block"),
    ("fec3_conv_K3_conv_depth5_BPSK.wav",      "convolutional", "convolutional"),
    ("fec4_conv_K7_pseudo_random_BPSK.wav",    "convolutional", "pseudo_random"),
    ("fec5_conv_K7_no_interleave_BPSK.wav",    "convolutional", "none"),
]

FEC_DIR = os.path.join(os.path.dirname(__file__), '..', 'backend', 'uploads', 'fec_demo')

SAMPLE_RATE  = 48_000
SYMBOL_RATE  = 1_200
CARRIER_FREQ = 1_200.0

print("=" * 65)
print("IQ_Wave FEC Detection Verification")
print("=" * 65)

passed = 0
for fname, expected_fec, expected_il in FILES:
    path = os.path.join(FEC_DIR, fname)
    print(f"\n[{fname}]")
    print(f"  Expected → FEC: {expected_fec}  |  Interleaving: {expected_il}")

    sig = load_signal(path=path, file_type="wav", sample_rate_hint=SAMPLE_RATE)

    demod_result = demodulate(
        iq=sig.iq,
        modulation="BPSK",
        sample_rate=sig.sample_rate,
        symbol_rate=SYMBOL_RATE,
        carrier_freq=CARRIER_FREQ,
    )
    bits = demod_result.hard_bits
    print(f"  Demod bits: {len(bits)}")

    result = identify_fec_and_interleaving(bits, max_interleave_candidates=64)

    detected_fec = result["fec"]["type"]
    detected_il  = result["interleaving"]["type"]
    fec_conf     = result["fec"]["confidence"]
    il_conf      = result["interleaving"]["confidence"]
    found        = result["found"]
    payload_text = result["payload"]["text"][:80]

    print(f"  Detected  → FEC: {detected_fec} ({fec_conf:.2%})  |  "
          f"Interleaving: {detected_il} ({il_conf:.2%})")
    print(f"  Found flag: {found}")
    if payload_text:
        print(f"  Payload   : {payload_text}")

    ok = (detected_fec == expected_fec)
    print(f"  {'✅ PASS' if ok else '❌ FAIL'}")
    if ok:
        passed += 1

print(f"\n{'='*65}")
print(f"Result: {passed}/{len(FILES)} signals correctly identified")
print(f"{'='*65}")
