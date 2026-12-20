import numpy as np
import scipy.io.wavfile as wavfile
import os

os.makedirs('scratch', exist_ok=True)

def text_to_bits(text):
    bits = bin(int.from_bytes(text.encode('utf-8'), 'big'))[2:]
    return bits.zfill(8 * ((len(bits) + 7) // 8))

# The requested message
message = "nivedha " * 20  # Repeated so the signal is long enough for the ML model to detect
bits = text_to_bits(message)
bit_array = np.array([int(b) for b in bits])

# Modulation parameters
sample_rate = 48000     # 48 kS/s
symbol_rate = 4800      # 4.8 kBaud
samples_per_symbol = sample_rate // symbol_rate

# BPSK: 0 -> -1, 1 -> +1
symbols = 2 * bit_array - 1

# Root Raised Cosine filter (simplification: simple rectangular pulse oversampling)
# We will just repeat the symbols to create a baseband signal
baseband = np.repeat(symbols, samples_per_symbol)

# Add a tiny bit of noise to make it realistic for the ML classifier
np.random.seed(42)
noise = np.random.normal(0, 0.05, len(baseband))
signal = baseband + noise

# Generate .wav (float32, 2 channels for I and Q)
# Since it's BPSK, all energy is in the I channel (Real), Q channel (Imaginary) is 0
wav_data = np.zeros((len(signal), 2), dtype=np.float32)
wav_data[:, 0] = signal

wav_path = "scratch/nivedha_signal.wav"
wavfile.write(wav_path, sample_rate, wav_data)

print(f"Success! Generated perfectly formatted WAV file at: {wav_path}")
print(f"Sample Rate: {sample_rate} S/s, Symbol Rate: {symbol_rate} Bd")
