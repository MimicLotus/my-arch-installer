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
            elif [ "$pkg" = "xdg-desktop-portal-umbriel-git" ] || [ "$pkg" = "xdg-desktop-portal-umbriel" ]; then
                echo "Attempting direct source build fallback for xdg-desktop-portal-umbriel..."
                sudo pacman -S --needed --noconfirm git meson ninja pkgconf nlohmann-json tomlplusplus wayland-protocols gtk4 libpipewire sdbus-cpp egl-gbm xdg-desktop-portal cairo libdrm wayland
                TMP_PORTAL="/tmp/xdg-desktop-portal-umbriel-build-fallback"
                rm -rf "$TMP_PORTAL"
                if git clone --depth 1 https://github.com/noctalia-dev/xdg-desktop-portal-umbriel.git "$TMP_PORTAL"; then
                    if meson setup "$TMP_PORTAL/build" "$TMP_PORTAL" --buildtype=release --prefix=/usr --libexecdir=lib && \
                       meson compile -C "$TMP_PORTAL/build" && \
                       sudo meson install -C "$TMP_PORTAL/build"; then
                        echo "xdg-desktop-portal-umbriel installed successfully from source."
                        rm -rf "$TMP_PORTAL"
                        continue
                    fi
                fi
                rm -rf "$TMP_PORTAL"
            elif [ "$pkg" = "umbriel-git" ] || [ "$pkg" = "umbriel" ]; then
                echo "Attempting direct source build fallback for Umbriel Compositor..."
                sudo pacman -S --needed --noconfirm git meson ninja pkgconf nlohmann-json tomlplusplus wayland-protocols wlroots0.20 cairo pango libdrm libinput libxkbcommon pixman wayland jemalloc
                TMP_UMBRIEL="/tmp/umbriel-build-fallback"
                rm -rf "$TMP_UMBRIEL"
                if git clone --depth 1 --recursive https://github.com/noctalia-dev/umbriel.git "$TMP_UMBRIEL"; then
                    git -C "$TMP_UMBRIEL" submodule update --init --recursive
                    if meson setup "$TMP_UMBRIEL/build" "$TMP_UMBRIEL" --buildtype=release --prefix=/usr && \
                       meson compile -C "$TMP_UMBRIEL/build" && \
                       sudo meson install -C "$TMP_UMBRIEL/build" --skip-subprojects; then
                        echo "Umbriel Compositor installed successfully from source."
                        rm -rf "$TMP_UMBRIEL"
                        continue
                    fi
                fi
                rm -rf "$TMP_UMBRIEL"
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


