import sys
import numpy as np
sys.path.append('/media/arnald/Projects/IQ_Wave/backend')

from dsp.ingest import load_signal
from dsp.parameter_estimation import estimate_parameters
from dsp.demodulators import demodulate

from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors

def draw_constellation(c, x, y, size, iq_data, title):
    c.setStrokeColor(colors.black)
    c.rect(x, y, size, size)
    c.drawString(x, y + size + 5, title)
    
    # axes
    c.setStrokeColor(colors.lightgrey)
    c.line(x + size/2, y, x + size/2, y + size)
    c.line(x, y + size/2, x + size, y + size/2)
    
    c.setStrokeColor(colors.blue)
    c.setFillColor(colors.blue)
    for point in iq_data[:1000]:
        px = x + size/2 + point.real * (size/3)
        py = y + size/2 + point.imag * (size/3)
        c.circle(px, py, 1.5, stroke=1, fill=1)

def main():
    pdf_path = "/home/arnald/.gemini/antigravity-ide/brain/d80d5684-6d78-49cc-b375-59f4417e4828/pipeline_test_report.pdf"
    c = canvas.Canvas(pdf_path, pagesize=letter)
    width, height = letter
    
    c.setFont("Helvetica-Bold", 16)
    c.drawString(50, height - 50, "IQ_Wave System Test Report")
    c.setFont("Helvetica", 10)
    
    def process(path, file_type):
        sig = load_signal(path, file_type=file_type, sample_rate_hint=8000)
        res = estimate_parameters(sig.iq, sig.sample_rate, progress_cb=lambda p,m: None)
        demod_res = demodulate(
            iq=sig.iq, modulation='BPSK', sample_rate=sig.sample_rate,
            symbol_rate=100.0, carrier_freq=0.0, deviation=0.0,
            progress_cb=lambda p,m: None
        )
        return sig, res, demod_res
    
    y = height - 90
    
    try:
        # IQ
        sig_iq, res_iq, demod_iq = process("scratch/test_signal.iq", "iq")
        c.setFillColor(colors.black)
        c.setFont("Helvetica-Bold", 12)
        c.drawString(50, y, "1. Format: .iq (complex64)")
        y -= 20
        c.setFont("Helvetica", 10)
        c.drawString(60, y, f"Length: {len(sig_iq.iq)} | Estimated Mod: {res_iq.modulation_type} | SNR: {res_iq.snr_db:.2f}dB")
        y -= 15
        c.drawString(60, y, f"Bits Demodulated: {demod_iq.bit_count} | EVM RMS: {demod_iq.evm_rms:.2f}%")
        y -= 15
        bits = "".join(str(b) for b in demod_iq.hard_bits[:100])
        c.drawString(60, y, f"Bits (first 100): {bits}")
        y -= 170
        draw_constellation(c, 60, y, 130, demod_iq.constellation, "I/Q Constellation (.iq)")
        
        y -= 50
        # WAV
        sig_wav, res_wav, demod_wav = process("scratch/test_signal.wav", "wav")
        c.setFillColor(colors.black)
        c.setFont("Helvetica-Bold", 12)
        c.drawString(50, y, "2. Format: .wav (float32)")
        y -= 20
        c.setFont("Helvetica", 10)
        c.drawString(60, y, f"Length: {len(sig_wav.iq)} | Estimated Mod: {res_wav.modulation_type} | SNR: {res_wav.snr_db:.2f}dB")
        y -= 15
        c.drawString(60, y, f"Bits Demodulated: {demod_wav.bit_count} | EVM RMS: {demod_wav.evm_rms:.2f}%")
        y -= 15
        bits2 = "".join(str(b) for b in demod_wav.hard_bits[:100])
        c.drawString(60, y, f"Bits (first 100): {bits2}")
        y -= 170
        draw_constellation(c, 60, y, 130, demod_wav.constellation, "I/Q Constellation (.wav)")
        
        y -= 50
        c.setFont("Helvetica-Bold", 12)
        if bits == bits2:
            c.setFillColor(colors.green)
            c.drawString(50, y, "CONCLUSION: SUCCESS - Both formats processed identically and bits match.")
        else:
            c.setFillColor(colors.red)
            c.drawString(50, y, "CONCLUSION: FAILURE - Mismatch detected.")
        
        c.save()
        print(f"Generated {pdf_path}")
    except Exception as e:
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()
