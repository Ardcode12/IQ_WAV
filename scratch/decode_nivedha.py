import sys
import os

# Add backend to path so we can import dsp modules
sys.path.append('/media/arnald/Projects/IQ_Wave/backend')

from dsp.ingest import load_signal
from dsp.parameter_estimation import estimate_parameters
from dsp.demodulators import demodulate

def bits_to_text(bits):
    # Group bits into 8-bit chunks and convert to characters
    chars = []
    for i in range(0, len(bits) - 7, 8):
        byte = bits[i:i+8]
        # Convert byte array to integer
        val = 0
        for bit in byte:
            val = (val << 1) | int(bit)
        
        # Only append printable ascii
        if 32 <= val <= 126:
            chars.append(chr(val))
    return "".join(chars)


def main():
    path = "scratch/nivedha_signal.wav"
    print(f"Loading {path}...")
    
    # 1. Load the WAV file (Sample rate is auto-detected from the file header)
    sig = load_signal(path, file_type="wav")
    
    # 2. Run Demodulation
    demod_res = demodulate(
        iq=sig.iq,
        modulation='BPSK',
        sample_rate=sig.sample_rate,
        symbol_rate=4800.0,
        carrier_freq=0.0,
        deviation=0.0,
        progress_cb=lambda p,m: None
    )
    
    # 3. Get the bits
    bits = demod_res.hard_bits
    
    # 4. In BPSK, sometimes bits are inverted (1 becomes 0, 0 becomes 1) due to phase ambiguity
    # Let's try both regular and inverted!
    inverted_bits = [1 - b for b in bits]
    
    text_normal = bits_to_text(bits)
    text_inverted = bits_to_text(inverted_bits)
    
    print("\n--- DECODING RESULTS ---")
    if "nivedha" in text_normal:
        print(f"Decoded Message: {text_normal[:100]}...")
    elif "nivedha" in text_inverted:
        print(f"Decoded Message: {text_inverted[:100]}...")
    else:
        print("Could not find the message clearly. Here is the raw decoded output:")
        print(text_normal[:100])

if __name__ == "__main__":
    main()
