import socket
import json
import binascii
import os
import time
import hashlib
from Crypto.Cipher import AES
from Crypto.Util.Padding import pad

# --- الإعدادات ---
AES_KEY_IOT = bytes([0x01,0x02,0x03,0x04,0x05,0x06,0x07,0x08,0x09,0x0A,0x0B,0x0C,0x0D,0x0E,0x0F,0x10])
FOG_ADDR = ("127.0.0.1", 5000)
COOJA_ADDR = ("127.0.0.1", 60001)

def get_aes_key_from_ki(ki_hex):
    """تحويل مفتاح الجلسة مهما كان طوله إلى مفتاح AES-128 ثابت باستخدام SHA-256"""
    return hashlib.sha256(ki_hex.encode()).digest()[:16]

def run_data_owner():
    print("\n🚀 [DO] STARTING DATA OWNER...")
    
    try:
        # 1) الاتصال بالـ Fog
        fog_sock = socket.socket()
        fog_sock.connect(FOG_ADDR)
        f_fog = fog_sock.makefile('r')

        init_data = json.loads(f_fog.readline().strip())
        OWNER_ID = init_data["id"]
        KI_HEX = init_data["ki"]
        POLICIES = init_data["policies"]
        
        # تحويل الـ KI إلى مفتاح AES صالح
        AES_KEY_KI = get_aes_key_from_ki(KI_HEX)
        
        print(f"🟢 [DO] Connected to Fog. ID: {OWNER_ID}")
        print(f"🔑 [DO] Session Key derived from KI.")

        # 2) اختيار السياسة
        selected_policy = POLICIES[0]
        fog_sock.sendall((json.dumps({"selected_policy": selected_policy}) + "\n").encode())
        print(f"📤 [DO] Policy Choice Sent: {selected_policy}")

        # 3) حلقة بث البيانات
        print(f"📡 [DO] Entering Streaming Mode...")
        
        while True:
            try:
                iot_sock = socket.socket()
                iot_sock.connect(COOJA_ADDR)
                f_iot = iot_sock.makefile('r')
                
                while True:
                    line = f_iot.readline().strip()
                    if not line: break
                    if "[" in line: continue 

                    # فك تشفير البيانات من IoT
                    cipher_iot = AES.new(AES_KEY_IOT, AES.MODE_ECB)
                    try:
                        plaintext = cipher_iot.decrypt(binascii.unhexlify(line)).decode().strip("\x00")
                        print(f"🔓 [FROM IoT] Data: {plaintext}")

                        # إعادة التشفير بـ KI (AES-CBC)
                        iv = os.urandom(16)
                        cipher_ki = AES.new(AES_KEY_KI, AES.MODE_CBC, iv)
                        ciphertext_ki = cipher_ki.encrypt(pad(plaintext.encode(), 16))
                        
                        packet = {
                            "owner_id": OWNER_ID,
                            "payload": {
                                "iv": binascii.hexlify(iv).decode(),
                                "data": binascii.hexlify(ciphertext_ki).decode()
                            }
                        }
                        fog_sock.sendall((json.dumps(packet) + "\n").encode())
                        print(f"✅ [TO FOG] Packet Sent.")
                        
                    except Exception as dec_err:
                        print(f"⚠️ [DECRYPTION ERROR]: {dec_err}")
                
            except (socket.error, ConnectionRefusedError):
                print("⚠ Waiting for IoT Node (Cooja)...")
                time.sleep(2)
                
    except Exception as e:
        print(f"❌ [FATAL ERROR]: {e}")

if __name__ == "__main__":
    run_data_owner()