"""
╔══════════════════════════════════════════════════════════════╗
║                  CLOUD SERVER  (cloud_server.py)            ║
║                                                              ║
║  Port 6000 ← Fog server forwards encrypted sensor data here ║
║  Port 8001 ← Data users query stored messages here          ║
╚══════════════════════════════════════════════════════════════╝
"""

import socket
import json
import threading
import traceback
import os
from datetime import datetime

DIV = "═" * 60
div = "─" * 60

def section(title: str):
    print(f"\n{DIV}")
    print(f"  {title}")
    print(DIV)

def ok(tag, msg):
    print(f"  ✅ [{tag}] {msg}")

def err(tag, msg):
    print(f"  ❌ [{tag}] {msg}")

def warn(tag, msg):
    print(f"  ⚠️  [{tag}] {msg}")

def info(tag, msg):
    print(f"  ℹ️  [{tag}] {msg}")

storage = {}
storage_lock = threading.Lock()
msg_counter = 0
STORAGE_FILE = "storage.json"

def load_storage():
    global storage, msg_counter
    if not os.path.exists(STORAGE_FILE):
        warn("STORAGE", f"{STORAGE_FILE} not found — creating new storage")
        storage = {}
        msg_counter = 0
        with open(STORAGE_FILE, "w") as f:
            json.dump({}, f, indent=2)
        return

    try:
        if os.path.getsize(STORAGE_FILE) == 0:
            warn("STORAGE", f"{STORAGE_FILE} empty — resetting")
            storage = {}
            msg_counter = 0
            with open(STORAGE_FILE, "w") as f:
                json.dump({}, f, indent=2)
            return

        with open(STORAGE_FILE, "r") as f:
            storage = json.load(f)

        max_id = 0
        for msgs in storage.values():
            for m in msgs:
                max_id = max(max_id, m.get("msg_id", 0))
        msg_counter = max_id

        ok("STORAGE", f"Loaded {STORAGE_FILE}")
        print(f"  📦 Owners loaded : {len(storage)}")
        print(f"  📨 Last msg ID   : {msg_counter}")
    except Exception as e:
        err("STORAGE", f"Load failed — resetting storage ({e})")
        storage = {}
        msg_counter = 0
        with open(STORAGE_FILE, "w") as f:
            json.dump({}, f, indent=2)

def save_storage():
    try:
        with open(STORAGE_FILE, "w") as f:
            json.dump(storage, f, indent=2)
        ok("STORAGE", f"Saved → {STORAGE_FILE}")
    except Exception as e:
        err("STORAGE", f"Save failed — {e}")
        traceback.print_exc()

def store_message(owner_id: str, data):
    global msg_counter
    with storage_lock:
        msg_counter += 1
        entry = {
            "msg_id": msg_counter,
            "owner_id": owner_id,
            "data": data,
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }
        storage.setdefault(owner_id, []).append(entry)
        save_storage()
        mid = msg_counter

    print(f"\n  📥 [STORED] msg #{mid}")
    print(f"  👤 Owner : {owner_id}")
    preview = str(data)[:60]
    print(f"  📦 Preview : {preview}...")
    _print_storage_table()
    return mid

def _print_storage_table():
    try:
        from tabulate import tabulate
        rows = []
        with storage_lock:
            for uid, messages in storage.items():
                for m in messages:
                    short = str(m["data"])
                    if len(short) > 40:
                        short = short[:40] + "..."
                    rows.append([m["msg_id"], uid, m["timestamp"], short])
        if rows:
            print(f"\n  📋 CLOUD STORAGE ({len(rows)} msgs)")
            print(tabulate(rows, headers=["#", "Owner", "Timestamp", "Data"], tablefmt="rounded_outline"))
    except ImportError:
        with storage_lock:
            total = sum(len(v) for v in storage.values())
        print(f"\n  📋 CLOUD STORAGE : {total} msg(s)")

def handle_fog_connection(conn, addr):
    section(f"FOG MESSAGE — {addr[0]}:{addr[1]}")
    raw = b""
    with conn:
        try:
            while True:
                chunk = conn.recv(4096)
                if not chunk:
                    break
                raw += chunk
                # الخروج المبكر إذا تم استلام سطر جديد (نهاية رسالة JSON)
                if b"\n" in raw:
                    break
        except Exception as e:
            err("FOG-RECV", f"Socket error — {e}")
            traceback.print_exc()
            return

    if not raw:
        warn("FOG-RECV", "Empty payload")
        return

    try:
        # فك سطر الـ JSON القادم من الـ Fog
        payload = json.loads(raw.decode().strip())
        
        owner_id = payload.get("owner_id")
        
        # 🔄 حل مشكلة المسميات: يدعم data أو secure_data تلقائياً لضمان الاستقرار
        data = payload.get("data") if payload.get("data") is not None else payload.get("secure_data")

        if not owner_id:
            err("FOG-RECV", "Missing owner_id")
            return

        if data is None:
            err("FOG-RECV", f"Missing data. Payload fields found: {list(payload.keys())}")
            return

        mid = store_message(owner_id, data)
        ok("FOG-RECV", f"Stored as message #{mid}")

    except json.JSONDecodeError as e:
        err("FOG-RECV", f"JSON decode error — {e}. Raw was: {raw}")
    except Exception as e:
        err("FOG-RECV", f"{type(e).__name__}: {e}")
        traceback.print_exc()

def fog_listener():
    try:
        srv = socket.socket()
        srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        srv.bind(("127.0.0.1", 6000))
        srv.listen(10)
    except OSError as e:
        err("FOG-LISTENER", f"Cannot bind port 6000 — {e}")
        return

    ok("FOG-LISTENER", "Listening on 127.0.0.1:6000")
    while True:
        try:
            conn, addr = srv.accept()
            print(f"\n  🟢 [FOG] Connection from {addr[0]}:{addr[1]}")
            threading.Thread(target=handle_fog_connection, args=(conn, addr), daemon=True).start()
        except Exception as e:
            err("FOG-LISTENER", f"Accept error — {e}")
            traceback.print_exc()

def handle_user_query(conn, addr):
    section(f"USER QUERY — {addr[0]}:{addr[1]}")
    raw = b""
    with conn:
        try:
            while True:
                chunk = conn.recv(4096)
                if not chunk:
                    break
                raw += chunk
        except Exception as e:
            err("USER-QUERY", f"Socket read error — {e}")
            return

    try:
        req = json.loads(raw.decode())
        action = req.get("action", "").strip()
        print(f"  🎯 Action = '{action}'")

        if action == "get_all":
            with storage_lock:
                all_msgs = [m for msgs in storage.values() for m in msgs]
            reply = {"status": "ok", "count": len(all_msgs), "messages": all_msgs}
        elif action == "get_user":
            uid = req.get("owner_id", "").strip()
            with storage_lock:
                msgs = list(storage.get(uid, []))
            reply = {"status": "ok", "owner_id": uid, "count": len(msgs), "messages": msgs}
        elif action == "get_stats":
            with storage_lock:
                stats = {uid: len(msgs) for uid, msgs in storage.items()}
                total = sum(stats.values())
            reply = {"status": "ok", "total_messages": total, "per_owner": stats}
        else:
            reply = {"status": "error", "reason": f"Unknown action '{action}'"}

        response = json.dumps(reply, indent=2).encode()
        conn.sendall(response)
        ok("USER-QUERY", f"Reply sent ({len(response)} bytes)")
    except Exception as e:
        err("USER-QUERY", f"{type(e).__name__}: {e}")
        traceback.print_exc()

def user_listener():
    try:
        srv = socket.socket()
        srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        srv.bind(("127.0.0.1", 8001))
        srv.listen(10)
    except OSError as e:
        err("USER-LISTENER", f"Cannot bind port 8001 — {e}")
        return

    ok("USER-LISTENER", "Listening on 127.0.0.1:8001")
    while True:
        try:
            conn, addr = srv.accept()
            print(f"\n  👤 [USER] Connection from {addr[0]}:{addr[1]}")
            threading.Thread(target=handle_user_query, args=(conn, addr), daemon=True).start()
        except Exception as e:
            err("USER-LISTENER", f"Accept error — {e}")
            traceback.print_exc()

if __name__ == "__main__":
    section("CLOUD SERVER STARTING")
    print("  Port 6000 → receives data from Fog")
    print("  Port 8001 → answers Data User queries")
    load_storage()

    t1 = threading.Thread(target=fog_listener, daemon=True, name="FogListener")
    t2 = threading.Thread(target=user_listener, daemon=True, name="UserListener")
    t1.start()
    t2.start()
    ok("CLOUD", "Both listeners active")

    try:
        t1.join()
    except KeyboardInterrupt:
        print("\n\n  🛑 Cloud server stopped by user")