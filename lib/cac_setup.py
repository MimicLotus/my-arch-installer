#!/usr/bin/env python3
import os
import sys
import subprocess
import shutil
import urllib.request
import tempfile
import zipfile

def setup_cac(log_callback=None):
    """Download DoD Certificate bundle and register OpenSC PKCS#11 in Chrome and Zen browser."""
    if log_callback: log_callback("==========================================================")
    if log_callback: log_callback("    DoD CAC Reader & Browser Certificate Setup            ")
    if log_callback: log_callback("==========================================================")

    # 1. Locate OpenSC library
    opensc_lib = ""
    for lib in ["/usr/lib/opensc-pkcs11.so", "/usr/lib/pkcs11/opensc-pkcs11.so", "/usr/lib64/opensc-pkcs11.so"]:
        if os.path.exists(lib):
            opensc_lib = lib
            break

    if not opensc_lib:
        msg = "[!] OpenSC PKCS#11 library not found. Skipping certificate setup."
        if log_callback: log_callback(msg)
        return False

    if log_callback: log_callback(f"[+] Found OpenSC library: {opensc_lib}")

    # 2. Enable pcscd socket
    try:
        subprocess.run(["sudo", "systemctl", "enable", "--now", "pcscd.socket"], check=False)
        if log_callback: log_callback("[+] Enabled pcscd.socket service.")
    except Exception as e:
        if log_callback: log_callback(f"[!] Warning enabling pcscd: {e}")

    # 3. Download & Extract DoD Certificate Bundle
    tmp_dir = tempfile.mkdtemp(prefix="dod_certs_")
    zip_path = os.path.join(tmp_dir, "AllCerts.zip")

    try:
        if log_callback: log_callback("[+] Downloading DoD Certificate Bundle from militarycac.com...")
        urllib.request.urlretrieve("https://militarycac.com/maccerts/AllCerts.zip", zip_path)

        extract_dir = os.path.join(tmp_dir, "extracted")
        with zipfile.ZipFile(zip_path, 'r') as zip_ref:
            zip_ref.extractall(extract_dir)

        cert_files = [os.path.join(extract_dir, f) for f in os.listdir(extract_dir) if f.endswith(".cer")]
        if log_callback: log_callback(f"[+] Extracted {len(cert_files)} DoD certificate files.")

        def configure_nss_db(target_name, db_path):
            os.makedirs(db_path, exist_ok=True)
            cert9 = os.path.join(db_path, "cert9.db")
            cert8 = os.path.join(db_path, "cert8.db")

            if not os.path.exists(cert9) and not os.path.exists(cert8):
                subprocess.run(["certutil", "-d", f"sql:{db_path}", "-N", "--empty-password"], check=False)

            subprocess.run(["modutil", "-dbdir", f"sql:{db_path}", "-add", "OpenSC PKCS#11", "-libfile", opensc_lib, "-force"], check=False)

            count = 0
            for cert in cert_files:
                nickname = os.path.splitext(os.path.basename(cert))[0]
                res = subprocess.run(["certutil", "-d", f"sql:{db_path}", "-A", "-t", "CT,C,C", "-n", nickname, "-i", cert], capture_output=True)
                if res.returncode == 0:
                    count += 1
            if log_callback: log_callback(f"    - Imported {count} DoD CAs into {target_name}")

        # Chrome/Chromium NSS DB
        home = os.environ.get("HOME", "")
        configure_nss_db("Chrome/Chromium", os.path.join(home, ".pki", "nssdb"))

        # Zen Browser profiles
        zen_dir = os.path.join(home, ".config", "zen")
        if os.path.exists(zen_dir):
            for entry in os.listdir(zen_dir):
                full_p = os.path.join(zen_dir, entry)
                if os.path.isdir(full_p):
                    configure_nss_db(f"Zen Profile ({entry})", full_p)

        # Config user p11-kit module
        p11_dir = os.path.join(home, ".config", "pkcs11", "modules")
        os.makedirs(p11_dir, exist_ok=True)
        with open(os.path.join(p11_dir, "opensc.module"), "w") as f:
            f.write(f"module: {opensc_lib}\n")

        if log_callback: log_callback("[✓] DoD CAC Reader & Browser Setup Complete.")
        return True
    except Exception as e:
        if log_callback: log_callback(f"[✗] Error during CAC setup: {e}")
        return False
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)

if __name__ == "__main__":
    setup_cac(print)
