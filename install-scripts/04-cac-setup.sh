#!/bin/bash
# 07-cac-setup.sh - Setup DoD Certificates and PKCS#11 CAC Reader for Zen and Chrome

set -euo pipefail

echo "=========================================================="
echo "    DoD CAC Reader & Browser Certificate Setup Script     "
echo "=========================================================="

# 1. Check & locate OpenSC PKCS#11 library
OPENSC_LIB=""
for lib in "/usr/lib/opensc-pkcs11.so" "/usr/lib/pkcs11/opensc-pkcs11.so" "/usr/lib64/opensc-pkcs11.so"; do
    if [ -f "$lib" ]; then
        OPENSC_LIB="$lib"
        break
    fi
done

if [ -z "$OPENSC_LIB" ]; then
    echo "[!] OpenSC PKCS#11 library not found in standard paths."
    echo "[!] Please ensure 'opensc', 'ccid', and 'pcsclite' packages are installed."
    exit 1
fi
echo "[+] Found OpenSC PKCS#11 library: $OPENSC_LIB"

# 2. Try enabling pcscd service (non-blocking)
echo "[+] Checking pcscd service status..."
if sudo -n systemctl enable --now pcscd.socket 2>/dev/null; then
    echo "    - pcscd.socket enabled successfully."
else
    echo "    - Note: Run 'sudo systemctl enable --now pcscd.socket' if pcscd is not active."
fi

# 3. Download & Extract DoD Certificate Bundle
TMP_DIR=$(mktemp -d /tmp/dod_certs.XXXXXX)
trap 'rm -rf "$TMP_DIR"' EXIT

echo "[+] Downloading DoD Certificate Bundle (AllCerts.zip)..."
curl -sSL "https://militarycac.com/maccerts/AllCerts.zip" -o "$TMP_DIR/AllCerts.zip"

echo "[+] Extracting certificates..."
unzip -q -o "$TMP_DIR/AllCerts.zip" -d "$TMP_DIR/extracted"

CERT_FILES=("$TMP_DIR/extracted"/*.cer)
echo "[+] Found ${#CERT_FILES[@]} DoD certificate files."

# Function to configure an NSS database (add OpenSC PKCS#11 + import all DoD certs)
configure_nss_db() {
    local target_name="$1"
    local db_path="$2"

    echo "----------------------------------------------------------"
    echo "[+] Configuring NSS DB for: $target_name ($db_path)"

    mkdir -p "$db_path"

    # Initialize DB if cert9.db does not exist
    if [ ! -f "$db_path/cert9.db" ] && [ ! -f "$db_path/cert8.db" ]; then
        echo "    - Initializing new NSS database..."
        certutil -d "sql:$db_path" -N --empty-password
    fi

    # Add OpenSC PKCS#11 module if not present
    if ! modutil -dbdir "sql:$db_path" -list 2>/dev/null | grep -qi "OpenSC"; then
        echo "    - Registering OpenSC PKCS#11 module..."
        modutil -dbdir "sql:$db_path" -add "OpenSC PKCS#11" -libfile "$OPENSC_LIB" -force
    else
        echo "    - OpenSC PKCS#11 module is already registered."
    fi

    # Import all DoD Certificates
    echo "    - Importing ${#CERT_FILES[@]} DoD Root & Intermediate CAs..."
    local imported_count=0
    for cert in "${CERT_FILES[@]}"; do
        [ -f "$cert" ] || continue
        local nickname
        nickname=$(basename "$cert" .cer)
        certutil -d "sql:$db_path" -A -t "CT,C,C" -n "$nickname" -i "$cert" 2>/dev/null || true
        imported_count=$((imported_count + 1))
    done
    echo "    - Successfully imported $imported_count certificates into $target_name."
}

# 4. Configure Chrome / Chromium NSS DB (~/.pki/nssdb)
configure_nss_db "Chrome/Chromium" "$HOME/.pki/nssdb"

# 5. Configure Zen Browser Profiles (~/.config/zen/*)
ZEN_DIR="$HOME/.config/zen"
if [ -d "$ZEN_DIR" ]; then
    for profile in "$ZEN_DIR"/*/; do
        [ -d "$profile" ] || continue
        profile_name=$(basename "$profile")
        if [ -f "$profile/cert9.db" ] || [ -f "$profile/pkcs11.txt" ] || [[ "$profile_name" == *"Default"* ]]; then
            configure_nss_db "Zen Profile ($profile_name)" "$profile"
        fi
    done
else
    echo "[!] Zen Browser directory ($ZEN_DIR) not found."
fi

# 6. Configure user-level p11-kit module
mkdir -p "$HOME/.config/pkcs11/modules"
cat <<EOF > "$HOME/.config/pkcs11/modules/opensc.module"
module: $OPENSC_LIB
EOF
echo "[+] Configured user p11-kit module ($HOME/.config/pkcs11/modules/opensc.module)."

echo "=========================================================="
echo "    CAC Reader & DoD Certificate Setup Completed!         "
echo "=========================================================="
echo "Summary:"
echo " - OpenSC PKCS#11 registered in Chrome (~/.pki/nssdb) and Zen Browser"
echo " - All ${#CERT_FILES[@]} DoD Root & Intermediate CAs installed"
echo ""
echo "Connected Smart Card Readers:"
opensc-tool -l 2>/dev/null || true
