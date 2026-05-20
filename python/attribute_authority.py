import re
from charm.toolbox.pairinggroup import PairingGroup
from charm.schemes.abenc.abenc_maabe_yj14 import MAABE

class AttributeAuthority:
    def __init__(self):
        print("\n" + "="*60)
        print("🏛️  MA-ABE INITIALIZATION & KEY GENERATION (AUTHORITY)")
        print("="*60)

        # 1. تعريف السياسات المتاحة في النظام
        self.policies = {
            "policy1": "(STUDENT@AUTH1 OR STAFF@AUTH1)",
            "policy2": "(MANAGER@AUTH1 AND RESEARCHER@AUTH1)",
            "Admin_Only": "ADMIN@AUTH1"
        }
        print("✅ Configured Policies:")
        for k, v in self.policies.items():
            print(f"   📋 {k:<15}: {v}")

        # 2. استخراج الميزات الفريدة من السياسات لمنع الأخطاء الإملائية
        print("\n[Validation] Extracting unique attributes...")
        self.all_attributes = set()
        for expr in self.policies.values():
            attrs = re.findall(r'([A-Z0-9_]+)@AUTH1', expr)
            for a in attrs:
                self.all_attributes.add(a)
        print(f"   📊 Total unique attributes found: {sorted(list(self.all_attributes))}")

        # 3. بناء بيئة التشفير الرياضية (المجموعة والنموذج)
        print("\n[1/3] Creating Pairing Group 'SS512'...")
        self.group = PairingGroup('SS512')
        print(f"   ✅ Pairing group created. Order: {self.group.order()}")

        print("\n[2/3] Loading MA-ABE Scheme (YJ14)...")
        self.maabe = MAABE(self.group)
        
        # توليد المعاملات العالمية (GPP) والمفتاح الرئيسي الافتراضي (GMK)
        self.GPP, self.GMK = self.maabe.setup()
        print("   ✅ Global parameters (GPP) generated successfully.")

        # 4. إعداد مفاتيح السلطة AUTH1 وتوليد الـ SK والـ PK
        self.auth_id = "AUTH1"
        self.authorities = {}
        print(f"\n[3/3] Setting up Authority '{self.auth_id}' and generating Master Keys...")
        self.maabe.setupAuthority(self.GPP, self.auth_id, sorted(list(self.all_attributes)), self.authorities)
        
        # استخراج المفاتيح للفحص والتوثيق فقط
        self._SK, self._PK, _ = self.authorities[self.auth_id]
        print(f"   ✅ Authority master setup completed:")
        print(f"      🔒 Master Secret Keys (SK): {list(self._SK.keys())} -> [STAY HERE - SECURE]")
        print(f"      🔓 Master Public Keys (PK): {list(self._PK.keys())} -> [SAFE TO SHARE]")
        print("="*60 + "\n 🎉 SYSTEM FULLY INITIALIZED BY AUTHORITY\n" + "="*60)

    def get_public_setup(self):
        """
        هذه الدالة تعطي الـ Fog فقط ما يحتاجه للتشفير.
        تأخذ التوبل الأصلي وتنزع منه الـ SK تماماً (تضع مكانه None) لحماية النظام أمنياً.
        """
        SK, PK, authAttrs = self.authorities[self.auth_id]
        
        # إصلاح وتجهيز الميزات بالاسم الكامل (STUDENT -> STUDENT@AUTH1) لمنع KeyError في مكتبة Charm
        fixed_authAttrs = {}
        for attr_key, attr_val in authAttrs.items():
            fixed_authAttrs[attr_key] = attr_val
            if '@' not in attr_key:
                fixed_authAttrs[f"{attr_key}@{self.auth_id}"] = attr_val

        # توبل عام وآمن تماماً للـ Fog: (نضع None بدل الـ SK لحجبه)
        public_authority = (None, PK, fixed_authAttrs)
        
        return self.maabe, self.GPP, public_authority, self.policies

# تشغيل وتوليد كل شيء فور استدعاء الملف
aa = AttributeAuthority()