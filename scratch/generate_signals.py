import numpy as np
import scipy.io.wavfile as wavfile
import struct
import os

os.makedirs('scratch', exist_ok=True)

def text_to_bits(text):
    bits = bin(int.from_bytes(text.encode('utf-8'), 'big'))[2:]
    return bits.zfill(8 * ((len(bits) + 7) // 8))

# Message to transmit
message = "HELLO IQ_WAVE TEST MESSAGE! " * 10
bits = text_to_bits(message)
bit_array = np.array([int(b) for b in bits])

# BPSK Modulation parameters
sample_rate = 8000
symbol_rate = 100
samples_per_symbol = sample_rate // symbol_rate

# Create symbols (0 -> -1, 1 -> 1)
symbols = 2 * bit_array - 1

# Oversample
baseband = np.repeat(symbols, samples_per_symbol)

# Add some noise
noise = np.random.normal(0, 0.1, len(baseband))
signal = baseband + noise

# Generate .iq (complex64)
iq_signal = np.zeros(len(signal), dtype=np.complex64)
iq_signal.real = signal

with open("scratch/test_signal.iq", "wb") as f:
    f.write(iq_signal.tobytes())

# Generate .wav (float32, 2 channels for I and Q)
wav_data = np.zeros((len(signal), 2), dtype=np.float32)
wav_data[:, 0] = signal

wavfile.write("scratch/test_signal.wav", sample_rate, wav_data)

print("Generated scratch/test_signal.iq and scratch/test_signal.wav")
