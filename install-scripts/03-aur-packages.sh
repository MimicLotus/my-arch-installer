#!/bin/bash
# 03-aur-packages.sh - Install AUR packages

LIST_FILE="packages/aur-list.txt"

if [ ! -f "$LIST_FILE" ]; then
    echo "AUR package list $LIST_FILE not found!"
    exit 1
fi

HELPER=""
if command -v yay &>/dev/null; then
    HELPER="yay"
elif command -v paru &>/dev/null; then
    HELPER="paru"
else
    echo "Neither yay nor paru is installed! Cannot install AUR packages."
    exit 1
fi

echo "Reading AUR package list..."
PACKAGES=()
while IFS= read -r pkg; do
    [[ -z "$pkg" || "$pkg" =~ ^# ]] && continue
    PACKAGES+=("$pkg")
done < "$LIST_FILE"

if [ ${#PACKAGES[@]} -eq 0 ]; then
    echo "No AUR packages found to install."
    exit 0
fi

echo "Installing AUR packages using $HELPER..."
if ! $HELPER -S --needed --noconfirm "${PACKAGES[@]}"; then
    echo "Batch installation encountered an error. Retrying packages individually..."
    FAILED=()
    for pkg in "${PACKAGES[@]}"; do
        echo "Installing $pkg..."
        if ! $HELPER -S --needed --noconfirm "$pkg"; then
            if [ "$pkg" = "wallust" ] && command -v cargo &>/dev/null; then
                echo "Attempting cargo fallback for wallust..."
                if cargo install wallust; then
                    echo "wallust installed successfully via cargo."
                    continue
                fi
            fi
            echo "Warning: Failed to install $pkg"
            FAILED+=("$pkg")
        fi
    done
    if [ ${#FAILED[@]} -gt 0 ]; then
        echo "The following AUR packages could not be installed: ${FAILED[*]}"
        # If non-critical AUR packages failed, exit 0 so installer can continue
    fi
fi

