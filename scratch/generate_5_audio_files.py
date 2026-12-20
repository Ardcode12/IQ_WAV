import os
import numpy as np
import scipy.io.wavfile as wavfile

# Output directory for generated audio files
OUTPUT_DIR = "/media/arnald/Projects/IQ_Wave/scratch/audio_messages"
os.makedirs(OUTPUT_DIR, exist_ok=True)

MESSAGES = [
    {
        "id": 1,
        "filename": "msg1_BPSK_eureka26.wav",
        "text": "I am particpatinga in the eruka 26",
        "modulation": "BPSK",
    },
    {
        "id": 2,
        "filename": "msg2_BPSK_team12.wav",
        "text": "i am in the software category and team 12",
        "modulation": "BPSK",
    },
    {
        "id": 3,
        "filename": "msg3_BPSK_jury_inputs.wav",
        "text": "the jury is well professnol and give more inputs",
        "modulation": "BPSK",
    },
    {
        "id": 4,
        "filename": "msg4_BPSK_review1_insights.wav",
        "text": "I have complited my review 1 and got good insights",
        "modulation": "BPSK",
    },
    {
        "id": 5,
        "filename": "msg5_BPSK_model_improvements.wav",
        "text": "i have done the cahgne dhte jury told improve the model and impiment in the web",
        "modulation": "BPSK",
    },
]

def text_to_bits(text: str) -> np.ndarray:
    """Convert string to 8-bit ASCII bit array"""
    bit_str = ''.join(bin(ord(c))[2:].zfill(8) for c in text)
    return np.array([int(b) for b in bit_str], dtype=np.int32)

def generate_bpsk_wav(text: str, filename: str, sample_rate: int = 48000, symbol_rate: int = 4800):
    # Repeat message with spacing so signal is long enough (~1.5s - 2.5s) for ML/demod
    repeated_text = (text.strip() + " ") * 8
    bits = text_to_bits(repeated_text)
    
    samples_per_symbol = sample_rate // symbol_rate
    
    # BPSK mapping: 0 -> -1.0, 1 -> +1.0
    symbols = 2.0 * bits - 1.0
    
    # Baseband rectangular pulse shaping
    baseband_i = np.repeat(symbols, samples_per_symbol)
    
    # Add minimal Gaussian noise for realism
    np.random.seed(42)
    noise = np.random.normal(0, 0.04, len(baseband_i))
    signal_i = (baseband_i + noise).astype(np.float32)
    signal_q = np.zeros_like(signal_i, dtype=np.float32)
    
    # Stereo WAV: Channel 0 = I (In-phase), Channel 1 = Q (Quadrature)
    wav_data = np.column_stack([signal_i, signal_q])
    
    out_path = os.path.join(OUTPUT_DIR, filename)
    wavfile.write(out_path, sample_rate, wav_data)
    
    duration = len(wav_data) / sample_rate
    print(f"Generated [{filename}]: {duration:.2f}s, {len(bits)} bits, Text: '{text}'")
    return out_path

def main():
    print(f"Generating 5 BPSK audio files in {OUTPUT_DIR}...\n")
    generated_files = []
    for item in MESSAGES:
        filepath = generate_bpsk_wav(
            text=item["text"],
            filename=item["filename"],
            sample_rate=48000,
            symbol_rate=4800
        )
        generated_files.append((item["filename"], item["text"], filepath))
        
    print("\nAll 5 files successfully generated!")

if __name__ == "__main__":
    main()
