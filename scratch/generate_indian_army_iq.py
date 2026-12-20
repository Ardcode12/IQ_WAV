import os
import json
import numpy as np
import scipy.io.wavfile as wavfile

# Output directory for Indian Army IQ captures
OUTPUT_DIR = "/media/arnald/Projects/IQ_Wave/scratch/indian_army_iq"
os.makedirs(OUTPUT_DIR, exist_ok=True)

MESSAGES = [
    {
        "id": 1,
        "filename_base": "indian_army_1_BPSK_service_before_self",
        "text": "Service Before Self - Indian Army",
        "description": "Official motto of the Indian Army (Seva Parmo Dharma)",
    },
    {
        "id": 2,
        "filename_base": "indian_army_2_BPSK_veerata_aur_vivek",
        "text": "Veerata Aur Vivek - Valour and Wisdom of the Indian Army",
        "description": "Motto emphasizing bravery and strategic wisdom",
    },
    {
        "id": 3,
        "filename_base": "indian_army_3_BPSK_kargil_operation_vijay",
        "text": "Operation Vijay 1999 - Kargil Victory and Bravery of Indian Army",
        "description": "Commemorating the historic Operation Vijay in Kargil",
    },
    {
        "id": 4,
        "filename_base": "indian_army_4_BPSK_siachen_glacier_warriors",
        "text": "Siachen Warriors - Guarding the Highest Battlefield on Earth at 20000 Feet",
        "description": "Honoring the brave troops guarding the Siachen Glacier",
    },
    {
        "id": 5,
        "filename_base": "indian_army_5_BPSK_balidan_param_vir_chakra",
        "text": "Balidan Param Dharam - Param Vir Chakra Bravehearts of the Indian Army",
        "description": "Honoring the supreme sacrifice of Param Vir Chakra recipients",
    },
]

def text_to_bits(text: str) -> np.ndarray:
    """Convert text string to 8-bit ASCII bit array"""
    bit_str = ''.join(bin(ord(c))[2:].zfill(8) for c in text)
    return np.array([int(b) for b in bit_str], dtype=np.int32)

def generate_iq_file(item: dict, sample_rate: int = 48000, symbol_rate: int = 4800):
    text = item["text"]
    filename_base = item["filename_base"]
    
    # Repeat message 8 times with trailing space for continuous transmission duration
    repeated_text = (text.strip() + " ") * 8
    bits = text_to_bits(repeated_text)
    
    samples_per_symbol = sample_rate // symbol_rate
    
    # BPSK mapping: 0 -> -1.0, 1 -> +1.0
    symbols = 2.0 * bits - 1.0
    
    # Baseband pulse shaping
    baseband_i = np.repeat(symbols, samples_per_symbol)
    
    # Add minimal Gaussian noise for realistic RF reception
    np.random.seed(42 + item["id"])
    noise_i = np.random.normal(0, 0.03, len(baseband_i))
    signal_i = (baseband_i + noise_i).astype(np.float32)
    signal_q = np.zeros_like(signal_i, dtype=np.float32)
    
    # 1. Interleaved float32 IQ data: [I0, Q0, I1, Q1, ...]
    iq_interleaved = np.empty((len(signal_i) * 2,), dtype=np.float32)
    iq_interleaved[0::2] = signal_i
    iq_interleaved[1::2] = signal_q
    
    iq_path = os.path.join(OUTPUT_DIR, f"{filename_base}.iq")
    iq_interleaved.tofile(iq_path)
    
    # 2. Standard SigMF Metadata (.sigmf-meta) sidecar
    sigmf_meta = {
        "global": {
            "core:datatype": "cf32_le",
            "core:sample_rate": float(sample_rate),
            "core:version": "1.0.0",
            "core:description": item["description"],
            "core:author": "IQ_Wave Indian Army Signals",
        },
        "captures": [
            {
                "core:sample_start": 0,
                "core:frequency": 0.0,
                "core:datetime": "2026-09-11T22:50:00Z"
            }
        ],
        "annotations": [
            {
                "core:sample_start": 0,
                "core:sample_count": len(signal_i),
                "core:label": "BPSK",
                "core:comment": f"Message: {text}"
            }
        ]
    }
    meta_path = os.path.join(OUTPUT_DIR, f"{filename_base}.sigmf-meta")
    with open(meta_path, "w") as f:
        json.dump(sigmf_meta, f, indent=2)
        
    # 3. Companion .wav file for convenience
    wav_path = os.path.join(OUTPUT_DIR, f"{filename_base}.wav")
    wav_data = np.column_stack([signal_i, signal_q])
    wavfile.write(wav_path, sample_rate, wav_data)
    
    duration = len(signal_i) / sample_rate
    print(f"Generated [{filename_base}]: {duration:.2f}s | Text: '{text}'")
    return iq_path, meta_path, wav_path

def main():
    print(f"Generating 5 Indian Army .iq and .sigmf-meta files in {OUTPUT_DIR}...\n")
    for item in MESSAGES:
        generate_iq_file(item)
    print("\nAll 5 Indian Army IQ captures created successfully!")

if __name__ == "__main__":
    main()
