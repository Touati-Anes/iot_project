import json
import base64
import pickle
import hashlib
import traceback
from web3 import Web3

# 🏛️ استيراد كائن السلطة (يقوم بقراءة sk.json تلقائياً لتوليد مفاتيح فك التشفير)
from attribute_authority import aa

GANACHE_URL = "http://127.0.0.1:8545"
CONTRACT_ADDRESS = "0x94a0DAA78e16a87Fb8B6405A3Da2029c80489cdf"

ABI = [
    {
        "name": "getUserCKI",
        "inputs": [{"name": "_userId", "type": "string"}],
        "outputs": [{"type": "string"}],
        "stateMutability": "view",
        "type": "function"
    }
]

DIV = "═" * 60
div = "─" * 60

def fetch_cki_from_blockchain(owner_id):
    print(f"\n{div}\n⛓️  [BLOCKCHAIN] Fetching CKI from Smart Contract...")
    try:
        w3 = Web3(Web3.HTTPProvider(GANACHE_URL))
        if not w3.is_connected():
            print("   ❌ Error: Cannot connect to Ganache!")
            return None
        
        checksum_address = Web3.to_checksum_address(CONTRACT_ADDRESS)
        contract = w3.eth.contract(address=checksum_address, abi=ABI)
        
        raw_cki_string = contract.functions.getUserCKI(owner_id).call()
        if not raw_cki_string:
            print("   ⚠️ Alert: CKI on Blockchain is empty!")
            return None
            
        print("   ✅ CKI retrieved successfully from Blockchain.")
        return raw_cki_string
    except Exception as e:
        print(f"   ❌ Blockchain Fetch Failed: {e}")
        return None

def deserialize_cki(raw_string):
    print(f"\n{div}\n📦 [DESERIALIZE] Reconstructing MA-ABE Ciphertext...")
    try:
        pickled_bytes = base64.b64decode(raw_string.encode('utf-8'))
        return pickle.loads(pickled_bytes)
    except Exception as e:
        print(f"   ❌ Deserialization failed: {e}")
        return None

def decrypt_cki(user_sk, cki_object, gid):
    print(f"\n{div}\n🔓 [MA-ABE DECRYPTION] Decrypting CKI using Charm Engine...")
    try:
        # بناء حزمة المفاتيح للمستخدم بالصيغة الرياضية لـ MA-ABE
        sk_bundle = {
            "GID": gid,
            "keys": {aa.auth_id: user_sk}
        }
        
        # فك التشفير الرياضي باستخدام كائنات السلطة المستوردة المربوطة بـ sk.json
        result = aa.maabe.decrypt(aa.GPP, sk_bundle, cki_object)
        if result is False:
            print("   ❌ ACCESS DENIED: Your attributes do not satisfy the policy!")
            return None
            
        # استخراج عنصر المجموعة وتحويله إلى مفتاح AES صلب (16 بايت)
        recovered_element = aa.maabe.group.extract_key(result)
        serialized_bytes = aa.maabe.group.serialize(recovered_element)
        
        aes_key = hashlib.sha256(serialized_bytes).digest()[:16]
        print("   ✅ Decryption Successful! GT Element Extracted & Hashed for AES-128.")
        return aes_key
    except Exception as e:
        print(f"   ❌ MA-ABE Decryption Failure: {e}")
        traceback.print_exc()
        return None

def main():
    print(DIV)
    print("      DATA USER SUBSYSTEM — DECRYPTION & VERIFICATION RUN")
    print(DIV)

    owner_id = "DO_101"
    gid = "user_alice"
    
    # 📝 الصفة الحالية للمستخدم (تطابق السياسة الأولى المسموحة وهي STUDENT)
    user_attributes = ["STUDENT"] 

    # 1️⃣ جلب المفتاح السري المخصص لـ Alice من الـ Authority (تعتمد داخلياً على الثبات عبر sk.json)
    print(f"📥 [REQUEST] Requesting Secret Key from Attribute Authority for {gid}...")
    user_sk = aa.get_user_secret_key(gid, user_attributes)
    print("   ✅ Secret Key (SK) received cleanly from Authority.")

    # 2️⃣ جلب الـ CKI المرفوع مسبقاً بواسطة الـ Fog من البلوكشين
    raw_cki = fetch_cki_from_blockchain(owner_id)
    if not raw_cki:
        print("\n🛑 Stopped: No CKI found on Blockchain. Ensure Fog node has registered it first.")
        return

    # تفكيك الكائن المشفر
    cki_object = deserialize_cki(raw_cki)
    if not cki_object: 
        return

    # 3️⃣ فك التشفير الرياضي واستخراج مفتاح الـ AES المشترك المتطابق
    aes_key = decrypt_cki(user_sk, cki_object, gid)
    if not aes_key:
        print("\n🛑 Stopped: Cryptographic key recovery failed.")
        return

    print(f"\n🎉 {DIV}")
    print(f"👑 METADATA ACCESS AUTHORIZED — SYMMETRIC AES KEY READY!")
    print(f"   🔑 Recovered AES-128 Key (Hex): {aes_key.hex()}")
    print(DIV)

if __name__ == "__main__":
    main()