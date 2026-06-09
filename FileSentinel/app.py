from flask import Flask, render_template, request
import pandas as pd
import uuid
import os
import hashlib
from datetime import datetime
from Crypto.Cipher import AES
from Crypto.Random import get_random_bytes
from Crypto.Util.Padding import pad, unpad
from re import search
import requests, json

app = Flask(__name__)

HASH_DB = "database/hashes.csv"
LOG_DB = "database/logs.csv"
UPLOAD_FOLDER = "uploads"
ENCRYPTED_FOLDER = "uploads/encrypted"
DECRYPTED_FOLDER = "uploads/decrypted"

VT_API_KEY = "1e73ed7f97b0cc5cb063c0e6a120d62900c60e73313aa614cecd59176e46599d"

os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(ENCRYPTED_FOLDER, exist_ok=True)
os.makedirs(DECRYPTED_FOLDER, exist_ok=True)

def generate_hashes(file):
    data = file.read()
    sha256 = hashlib.sha256(data).hexdigest()
    sha512 = hashlib.sha512(data).hexdigest()
    file.seek(0)
    return sha256, sha512

def save_hash(file_name, sha256, sha512):
    file_id = str(uuid.uuid4())[:8]

    new_row = {
        "file_id": file_id,
        "file_name": file_name,
        "sha256": sha256,
        "sha512": sha512
    }

    if os.path.exists(HASH_DB):
        df = pd.read_csv(HASH_DB)
    else:
        df = pd.DataFrame(columns=["file_id", "file_name", "sha256", "sha512"])

    df = pd.concat([df, pd.DataFrame([new_row])], ignore_index=True)
    df.to_csv(HASH_DB, index=False)

    return file_id

def log_action(file_name, action):
    log_entry = {
        "file_name": file_name,
        "action": action,
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    }

    if os.path.exists(LOG_DB):
        df = pd.read_csv(LOG_DB)
    else:
        df = pd.DataFrame(columns=["file_name", "action", "timestamp"])

    df = pd.concat([df, pd.DataFrame([log_entry])], ignore_index=True)
    df.to_csv(LOG_DB, index=False)

def encrypt_file_data(data):
    key = get_random_bytes(16)
    cipher = AES.new(key, AES.MODE_CBC)
    ciphertext = cipher.encrypt(pad(data, AES.block_size))
    return key, cipher.iv, ciphertext

def decrypt_file_data(key, encrypted_blob):
    iv = encrypted_blob[:16]
    ciphertext = encrypted_blob[16:]
    cipher = AES.new(key, AES.MODE_CBC, iv)
    plaintext = unpad(cipher.decrypt(ciphertext), AES.block_size)
    return plaintext

def check_integrity(file_id, uploaded_file):
    if not os.path.exists(HASH_DB):
        return False, "Hash database not found.",'',''

    df = pd.read_csv(HASH_DB)
    if "-" in file_id:
        provided_file_id, provided_key_hex = file_id.split("-", 1)
    else:
        provided_file_id, provided_key_hex = file_id, None
    matched_rows = df[df["file_id"] == provided_file_id]

    if matched_rows.empty:
        return False, "Invalid File ID. No record found.",'',''

    stored_sha256 = matched_rows.iloc[0]["sha256"]
    stored_sha512 = matched_rows.iloc[0]["sha512"]
    stored_name = matched_rows.iloc[0]["file_name"]

    new_sha256, new_sha512 = generate_hashes(uploaded_file)

    if stored_sha256 == new_sha256 and stored_sha512 == new_sha512:
        return True, "Integrity Verified: File is unchanged.",'',''
    else:
        if not provided_key_hex:
            return False, "Integrity Check Failed: File has been tampered with! Provide Secret key for detailed comparison",'',''

        enc_path = os.path.join(ENCRYPTED_FOLDER, stored_name + ".enc")
        if not os.path.exists(enc_path):
            return False, "Integrity Check Failed: File has been tampered with and no encrypted backup found.",'',''

        try:
            key = bytes.fromhex(provided_key_hex)
            with open(enc_path, "rb") as ef:
                encrypted_blob = ef.read()

            plaintext = decrypt_file_data(key, encrypted_blob)

            recovered_path = os.path.join(DECRYPTED_FOLDER, f"recovered_{stored_name}")
            with open(recovered_path, "wb") as rf:
                rf.write(plaintext)

            try:
                uploaded_file.seek(0)
                uploaded_bytes = uploaded_file.read()
            except Exception:
                uploaded_bytes = b""

            encodings = ["utf-8", "latin-1"]
            text_diff = None
            for enc in encodings:
                try:
                    rec_text = plaintext.decode(enc, errors="strict").splitlines()
                    up_text = uploaded_bytes.decode(enc, errors="strict").splitlines()
                    import difflib
                    diff = list(difflib.unified_diff(
                        rec_text,
                        up_text,
                        fromfile="recovered_"+stored_name,
                        tofile="uploaded_"+uploaded_file.filename,
                        lineterm=""
                    ))
                    text_diff = "\n".join(diff) if diff else ""
                    break
                except Exception:
                    continue

            if text_diff is not None:
                diff_text = text_diff if text_diff else "No textual differences found, but hashes still mismatch."
                
                API_KEY = "AIzaSyAkZEhK4n-vPV5K8XR1QW3aCL41lY_cKU0"

                url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-flash-latest:generateContent?key={API_KEY}"

                data = {
                    "contents": [
                        {
                            "parts": [
                                {"text": f"{diff_text}\n\nIdentify the intent of the change being made keep it very short and precise"}
                            ]
                        }
                    ]
                }

                response = requests.post(url, json=data)

                if response.status_code == 200:answer = response.json()['candidates'][0]['content']['parts'][0]['text']
                else:print(f"Error: {response.status_code}\n{response.text}")
                
                return False, f"Integrity Check Failed: Backup decrypted to {recovered_path}.",diff_text,answer

            # Fallback: produce a readable hexdump-style diff with line numbers for differing 16-byte blocks
            def hexdump_lines(b):
                lines = []
                for i in range(0, len(b), 16):
                    chunk = b[i:i+16]
                    hex_part = " ".join(f"{x:02x}" for x in chunk)
                    ascii_part = "".join((chr(x) if 32 <= x <= 126 else ".") for x in chunk)
                    lines.append((i, hex_part, ascii_part))
                return lines

            rec_lines = hexdump_lines(plaintext)
            up_lines = hexdump_lines(uploaded_bytes)

            max_lines = max(len(rec_lines), len(up_lines))
            changes = []
            for idx in range(max_lines):
                r = rec_lines[idx] if idx < len(rec_lines) else (idx*16, "", "")
                u = up_lines[idx] if idx < len(up_lines) else (idx*16, "", "")
                if r[1] != u[1]:
                    addr = r[0]
                    changes.append(f"Offset 0x{addr:08x}:\n  recovered: {r[1]}\n  uploaded : {u[1]}\n  ascii rec: {r[2]}\n  ascii up : {u[2]}")

            if not changes:
                return False, f"Integrity Check Failed: Backup decrypted to {recovered_path}. No block-level differences found, but hashes still mismatch."

            # Limit output size
            max_output_chars = 20000
            out = "\n\n".join(changes)
            if len(out) > max_output_chars:
                out = out[:max_output_chars] + "\n...output truncated..."

            return False, f"Integrity Check Failed: Backup decrypted to {recovered_path}.\nHex-diff (changed 16-byte blocks):\n{out}"
        except Exception as e:
            return False, f"Integrity Check Failed: Error during backup decryption - {str(e)}"

def check_malware(file_hash):
    url = f"https://www.virustotal.com/api/v3/files/{file_hash}"
    headers = {
        "x-apikey": VT_API_KEY
    }

    response = requests.get(url, headers=headers)

    if response.status_code == 200:
        data = response.json()
        stats = data["data"]["attributes"]["last_analysis_stats"]

        malicious = stats.get("malicious", 0)
        suspicious = stats.get("suspicious", 0)
        harmless = stats.get("harmless", 0)
        undetected = stats.get("undetected", 0)

        return f"Malicious: {malicious}, Suspicious: {suspicious}, Harmless: {harmless}, Undetected: {undetected}"

    elif response.status_code == 404:
        return "File not found in VirusTotal database."

    else:
        return f"Error checking malware. Status code: {response.status_code}"

@app.route("/", methods=["GET", "POST"])
def home():
    if request.method == "POST":
        action = request.form.get("action")
        uploaded_file = request.files.get("file")

        if not uploaded_file or uploaded_file.filename == "":
            return render_template("index.html", error="Please upload a file.")

        file_data = uploaded_file.read()
        uploaded_file.seek(0)

        if action == "secure":
            sha256, sha512 = generate_hashes(uploaded_file)
            file_id = save_hash(uploaded_file.filename, sha256, sha512)
            log_action(uploaded_file.filename, "Hash generated")

            # Check malware before encrypting/storing the file
            result = check_malware(sha256)
            log_action(uploaded_file.filename, "Malware checked")

            # parse "Malicious: X, Suspicious: Y, Harmless: Z, Undetected: W"
            try:
                parts = {k.split(":")[0].strip(): int(k.split(":")[1].strip()) for k in result.split(",")}
                malicious_count = parts.get("Malicious", 0)
            except Exception:
                malicious_count = 0

            if malicious_count > 0:
                return render_template(
                    "index.html",
                    error="Upload blocked: file detected as malicious.",
                    file_name=uploaded_file.filename,
                    malware_result=result
                )

            # proceed to encrypt/store only if not malicious
            key, iv, ciphertext = encrypt_file_data(file_data)

            encrypted_path = os.path.join(ENCRYPTED_FOLDER, uploaded_file.filename + ".enc")
            with open(encrypted_path, "wb") as f:
                f.write(iv + ciphertext)

            key_hex = key.hex()
            log_action(uploaded_file.filename, "File encrypted")

            return render_template(
                "index.html",
                success="File Securely Stored successfully.",
                file_name=uploaded_file.filename,
                file_id=file_id,
                sha256=sha256,
                sha512=sha512,
                encrypted_file=encrypted_path,
                secret_key=key_hex,
                malware_result=result
            )

        elif action == "decrypt":
            key_hex = request.form.get("secret_key")

            if not key_hex:
                return render_template("index.html", error="Secret key is required for decryption.")

            try:
                key = bytes.fromhex(key_hex)
                plaintext = decrypt_file_data(key, file_data)

                original_name = uploaded_file.filename
                if original_name.endswith(".enc"):
                    original_name = original_name[:-4]

                decrypted_path = os.path.join(DECRYPTED_FOLDER, "decrypted_" + original_name)
                with open(decrypted_path, "wb") as f:
                    f.write(plaintext)

                log_action(uploaded_file.filename, "File decrypted")

                return render_template(
                    "index.html",
                    success="File decrypted successfully.",
                    file_name=uploaded_file.filename,
                    decrypted_file=decrypted_path
                )
            except Exception as e:
                return render_template("index.html", error=f"Decryption failed: {str(e)}")

        elif action == "integrity":
            file_id_input = request.form.get("file_id_input")

            if not file_id_input:
                return render_template("index.html", error="File ID is required for integrity check.")

            is_valid, message,diff_text,threat_intention = check_integrity(file_id_input, uploaded_file)
            log_action(uploaded_file.filename, "Integrity checked")

            if is_valid:
                return render_template(
                    "index.html",
                    success=message,
                    file_name=uploaded_file.filename
                )
            else:
                return render_template(
                    "index.html",
                    error=message,
                    file_name=uploaded_file.filename,
                    diff_text=diff_text,
                    threat_intention=threat_intention
                )

        elif action == "malware":
            sha256, _ = generate_hashes(uploaded_file)
            result = check_malware(sha256)
            log_action(uploaded_file.filename, "Malware checked")

            return render_template(
                "index.html",
                success="Malware check completed.",
                file_name=uploaded_file.filename,
                malware_result=result
            )
    return render_template("index.html")


if __name__ == "__main__":
    app.run()