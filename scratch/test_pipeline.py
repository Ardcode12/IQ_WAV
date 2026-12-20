import sys
import os

# Add backend to path so we can import dsp modules
sys.path.append('/media/arnald/Projects/IQ_Wave/backend')

from dsp.ingest import load_signal
from dsp.parameter_estimation import estimate_parameters
from dsp.demodulators import demodulate

def test_file(path, file_type):
    print(f"--- Testing {path} ---")
    sig = load_signal(path, file_type=file_type, sample_rate_hint=8000)
    print(f"Loaded signal. Length: {len(sig.iq)}, Sample rate: {sig.sample_rate}")
    
    # Param estimation
    def cb(pct, msg):
        pass
    
    res = estimate_parameters(sig.iq, sig.sample_rate, progress_cb=cb)
    print(f"Estimated Mod: {res.modulation_type}, Symbol Rate: {res.symbol_rate}, SNR: {res.snr_db:.2f}dB")
    
    # Demodulation
    demod_res = demodulate(
        iq=sig.iq,
        modulation='BPSK',
        sample_rate=sig.sample_rate,
        symbol_rate=100.0,
        carrier_freq=0.0,
        deviation=0.0,
        progress_cb=cb
    )
    
    print(f"Demodulated {demod_res.bit_count} bits. EVM RMS: {demod_res.evm_rms:.2f}%")
    bits_str = "".join(str(b) for b in demod_res.hard_bits[:100])
    print(f"First 100 bits: {bits_str}")
    return bits_str

try:
    bits_iq = test_file("scratch/test_signal.iq", "iq")
    print()
    bits_wav = test_file("scratch/test_signal.wav", "wav")
    
    if bits_iq == bits_wav:
        print("\nSUCCESS! Both .iq and .wav yielded identical first 100 bits.")
    else:
        print("\nFAILED! Bit mismatches detected.")
except Exception as e:
    import traceback
    traceback.print_exc()
