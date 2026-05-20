import socket
import json
import binascii
import traceback
import re
import pickle
import base64

from web3 import Web3
from charm.toolbox.pairinggroup import GT

# 🏛️ استيراد معاملات التشفير العامة والآمنة من السلطة مباشرة
from attribute_authority import aa

# تفكيك الإعدادات العامة
maabe, GPP, public_authority, fog_payload = aa.get_public_setup()

# ─────────────────────────────────────────────
# CONFIG & BLOCKCHAIN CONFIGURATION
# ─────────────────────────────────────────────
GANACHE_URL = "http://127.0.0.1:8545"
RAW_CONTRACT_ADDRESS = "0x6A1D84A7abd18233cD247a30D3AAC276004B9bd7"

def sanitize_ethereum_address(addr_str):
    match = re.search(r'0x[a-fA-F0-9]{40}', addr_str.strip())
    if match:
        return match.group(0)
    return addr_str.strip()

CLEANED_ADDR = sanitize_ethereum_address(RAW_CONTRACT_ADDRESS)
CONTRACT_ADDRESS = Web3.to_checksum_address(CLEANED_ADDR)

def serialize_ciphertext(ct):
    try:
        pickled = pickle.dumps(ct, protocol=pickle.HIGHEST_PROTOCOL)
        return base64.b64encode(pickled).decode('utf-8')
    except Exception as e:
        return str(ct)

def store_on_chain(w3, contract, owner_id, cki):
    account = w3.eth.accounts[0]
    try:
        tx = contract.functions.registerUser(owner_id, cki).transact({"from": account, "gas": 2000000})
        w3.eth.wait_for_transaction_receipt(tx)
        print("   ✅ Stored on blockchain successfully")
        return True
    except Exception as e:
        print(f"   ❌ Blockchain storage failed: {e}")
        return False

# ─────────────────────────────────────────────
# CORE CONNECTION HANDLER
# ─────────────────────────────────────────────
def handle(conn):
    try:
        f = conn.makefile("r")
        owner_id = "DO_101"

        print("\n" + "="*60 + "\n📥 NEW DATA OWNER CONNECTION\n" + "="*60)

        print("🔑 Generating KI (random GT element)...")
        ki = maabe.group.random(GT)
        ki_hex = binascii.hexlify(maabe.group.serialize(ki)).decode()
        
        init_payload = {
            "id": owner_id,
            "ki": ki_hex,
            "policies": list(fog_payload.keys())
        }
        conn.sendall(json.dumps(init_payload).encode() + b"\n")
        print("📤 Sent init payload to Data Owner")

        line = f.readline().strip()
        if not line:
            return

        choice = json.loads(line)
        policy = choice.get("selected_policy")
        print(f"📥 Selected Policy from Data Owner: {policy}")

        if policy not in fog_payload:
            print(f"❌ Unknown policy '{policy}'")
            conn.sendall(json.dumps({"error": "Unknown policy"}).encode() + b"\n")
            return

        policy_expr = fog_payload[policy]
        print(f"📋 Policy Expression: {policy_expr}")

        print("\n🔐 [ENCRYPTION] Starting MA-ABE encryption using Public Parameters...")
        try:
            ct = maabe.encrypt(GPP, policy_expr, ki, public_authority)
            print("✅ MA-ABE Encryption Successful! (No Secret Keys were used by Fog)")
        except Exception as e:
            print(f"❌ MA-ABE Encryption Failed: {e}")
            traceback.print_exc()
            conn.sendall(json.dumps({"error": f"Encryption failed: {str(e)}"}).encode() + b"\n")
            return

        print("\n📦 Serializing ciphertext...")
        cki = serialize_ciphertext(ct)
        
        print("\n⛓️ Storing on blockchain...")
        w3 = Web3(Web3.HTTPProvider(GANACHE_URL))
        if w3.is_connected():
            contract = w3.eth.contract(address=CONTRACT_ADDRESS, abi=[
                {
                    "inputs": [
                        {"name": "_userId", "type": "string"},
                        {"name": "_cki",    "type": "string"}
                    ],
                    "name": "registerUser",
                    "outputs": [],
                    "stateMutability": "nonpayable",
                    "type": "function"
                }
            ])
            store_on_chain(w3, contract, owner_id, cki)
        else:
            print("⚠️ Ganache not connected. Skipping blockchain storage.")

        conn.sendall(json.dumps({
            "status": "encrypted",
            "message": "Ready"
        }).encode() + b"\n")
        print("\n📡 Confirmation sent! System fully operational...")

        print("\n" + "~"*60)
        print("🚀 LIVE DATA STREAMING PASS-THROUGH ACTIVE")
        print("~"*60)

        # 🔄 استقبال البث وتوحيد الصيغة قبل الإرسال إلى السحاب لضمان استقرار المفاتيح
        while True:
            line = f.readline()
            if not line:
                print("⚠️ Data Owner stream ended or disconnected.")
                break
            
            clean_line = line.strip()
            if not clean_line:
                continue

            print(f"📥 🔒 [Fog Transit Received Encrypted Data]: {clean_line}")

            # تعديل الهيكلية النصية تلقائياً لتوافق نظام السحاب
            try:
                data_json = json.loads(clean_line)
                
                # 🛠️ الإصلاح هنا: استخراج البيانات سواء كانت في "payload" أو "data" أو "secure_data"
                if "payload" in data_json:
                    extracted_content = data_json["payload"]
                else:
                    extracted_content = data_json.get("data") or data_json.get("secure_data")

                final_payload = {
                    "owner_id": data_json.get("owner_id", owner_id),
                    "data": extracted_content
                }
                ready_to_send = json.dumps(final_payload) + "\n"
            except Exception:
                # إذا كانت القراءة غير منسقة كـ JSON، نرسلها كبنية موحدة افتراضية
                ready_to_send = json.dumps({"owner_id": owner_id, "data": clean_line}) + "\n"

            try:
                with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                    s.settimeout(5)
                    s.connect(("127.0.0.1", 6000))
                    s.sendall(ready_to_send.encode())
                print("   ➡️ 🚀 [Fog Transit Forwarded]: Forwarded to Cloud Node successfully.")
                print("-" * 50)
            except Exception as cloud_err:
                print(f"   ❌ [Fog Transit Forwarded Failed]: Could not reach Cloud server. Error: {cloud_err}")
                print("-" * 50)

    except Exception as e:
        print(f"\n❌ FATAL ERROR IN FOG: {e}")
        traceback.print_exc()
    finally:
        conn.close()
        print("🔒 Connection closed\n")

def start():
    s = socket.socket()
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind(("127.0.0.1", 5000))
    s.listen()
    print("\n" + "="*60 + "\n🌫️  FOG NODE STARTED\n" + "="*60)
    print("Listening on 127.0.0.1:5000\n" + "="*60 + "\n")

    while True:
        try:
            conn, addr = s.accept()
            print(f"🟢 Connection from: {addr}")
            handle(conn)
        except KeyboardInterrupt:
            print("\n⏹️ Shutting down fog node...")
            break
        except Exception as e:
            print(f"⚠️ Accept error: {e}")

if __name__ == "__main__":
    start()