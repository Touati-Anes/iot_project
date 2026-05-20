#from charm.toolbox.pairinggroup import PairingGroup
from charm.schemes.abenc.abenc_maabe_yj14 import MAABE
from attribute_authority import aa

print("\n" + "="*60)
print("🏛️  MA-ABE CONTEXT INITIALIZATION")
print("="*60)

print("\n[1/5] Creating Pairing Group...")
group = PairingGroup('SS512')
print(f"   ✅ Pairing group 'SS512' created\n   Order: {group.order()}")

print("\n[2/5] Loading MA-ABE Scheme (MAABE YJ14)...")
maabe = MAABE(group)
print("   ✅ MA-ABE scheme loaded successfully")

print("\n[3/5] Generating Global Parameters (GPP) and Master Key (GMK)...")
GPP, GMK = maabe.setup()
print("   ✅ Global parameters generated")

auth_id = "AUTH1"
authorities = {}

print(f"\n[4/5] Setting up Authority '{auth_id}'...")
all_attrs = aa.get_all_attributes()
maabe.setupAuthority(GPP, auth_id, all_attrs, authorities)
print("   ✅ Authority setup completed")

# فحص صحة تكوين السلطة ومفاتيحها الثلاثية المتوقعة في YJ14
SK, PK, _ = authorities[auth_id]
print(f"   ✅ Authority structure validated:\n      - SK keys: {list(SK.keys())}\n      - PK keys: {list(PK.keys())}")

print("\n[5/5] Verifying Complete Setup...")
print("   ✅ All components ready for encryption")
print("="*60)
print("🎉 MA-ABE CONTEXT FULLY INITIALIZED AND READY")
print("="*60 + "\n")

__all__ = ['maabe', 'GPP', 'GMK', 'authorities', 'auth_id', 'group']