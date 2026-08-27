#!/usr/bin/env bash
# 05-display-manager.sh - Display Manager Selection (Noctalia Greeter / SDDM / None)

set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

echo "=== Display Manager Selection ==="
echo "1) Noctalia Greeter (greetd + frosted blur + avatar support) [Recommended]"
echo "2) SDDM (Simple SDDM 2 theme)"
echo "3) None (Console / TTY login)"

read -rp "Select Display Manager [1-3] (Default: 1): " dm_choice || dm_choice="1"

case "${dm_choice:-1}" in
    1)
        echo "[*] Setting up Noctalia Greeter (greetd)..."
        sudo pacman -S --needed --noconfirm greetd accountsservice polkit dbus
        if ! command -v noctalia-greeter &>/dev/null && [ ! -f /usr/bin/noctalia-greeter-session ]; then
            if command -v yay &>/dev/null; then
                yay -S --needed --noconfirm noctalia-greeter || true
            elif command -v paru &>/dev/null; then
                paru -S --needed --noconfirm noctalia-greeter || true
            fi
        fi
        sudo systemctl enable --now accounts-daemon.service


        # Greeter dir and permissions
        sudo mkdir -p /var/lib/noctalia-greeter
        sudo chown -R greeter:greeter /var/lib/noctalia-greeter 2>/dev/null || true

        # Deploy custom greeter.toml
        if [ -f "$SCRIPT_DIR/configs/noctalia-greeter/greeter.toml" ]; then
            sudo cp "$SCRIPT_DIR/configs/noctalia-greeter/greeter.toml" /var/lib/noctalia-greeter/greeter.toml
            sudo chown greeter:greeter /var/lib/noctalia-greeter/greeter.toml
            sudo chmod 644 /var/lib/noctalia-greeter/greeter.toml
        fi

        # Generate frosted Gaussian blur wallpaper for greeter
        WALLPAPER_SRC="$HOME/Pictures/wallpapers/Green Void Lotus.png"
        [ -f "$WALLPAPER_SRC" ] || WALLPAPER_SRC="$SCRIPT_DIR/configs/wallpapers/Green Void Lotus.png"
        GEN_SCRIPT="$HOME/.config/noctalia/scripts/generate_greeter_wallpaper.py"
        [ -f "$GEN_SCRIPT" ] || GEN_SCRIPT="$SCRIPT_DIR/configs/dotfiles/noctalia/scripts/generate_greeter_wallpaper.py"
        if [ -f "$GEN_SCRIPT" ] && [ -f "$WALLPAPER_SRC" ]; then
            python3 "$GEN_SCRIPT" "$WALLPAPER_SRC" /tmp/noctalia_greeter_wallpaper.png 2>/dev/null || true
            if [ -f /tmp/noctalia_greeter_wallpaper.png ]; then
                sudo cp /tmp/noctalia_greeter_wallpaper.png /var/lib/noctalia-greeter/wallpaper.png
                sudo cp /tmp/noctalia_greeter_wallpaper.png /var/lib/noctalia-greeter/wallpaper-eDP-1.png
                sudo chown greeter:greeter /var/lib/noctalia-greeter/wallpaper*.png
                sudo chmod 644 /var/lib/noctalia-greeter/wallpaper*.png
            fi
        elif [ -f "$WALLPAPER_SRC" ]; then
            sudo cp "$WALLPAPER_SRC" /var/lib/noctalia-greeter/wallpaper.png
            sudo cp "$WALLPAPER_SRC" /var/lib/noctalia-greeter/wallpaper-eDP-1.png
            sudo chown greeter:greeter /var/lib/noctalia-greeter/wallpaper*.png
            sudo chmod 644 /var/lib/noctalia-greeter/wallpaper*.png
        fi

        # Deploy Polkit rule for passwordless greeter appearance sync
        if [ -f "$SCRIPT_DIR/configs/noctalia-greeter/50-noctalia-greeter.rules" ]; then
            sudo mkdir -p /etc/polkit-1/rules.d
            sudo cp "$SCRIPT_DIR/configs/noctalia-greeter/50-noctalia-greeter.rules" /etc/polkit-1/rules.d/50-noctalia-greeter.rules
            sudo chmod 644 /etc/polkit-1/rules.d/50-noctalia-greeter.rules
        fi

        # User avatar in AccountsService
        CURRENT_USER="${USER:-$(id -un)}"
        AVATAR_PATH="$HOME/Pictures/wallpapers/GlitchLotus.png"
        [ -f "$AVATAR_PATH" ] || AVATAR_PATH="$SCRIPT_DIR/configs/wallpapers/GlitchLotus.png"
        if [ -f "$AVATAR_PATH" ]; then
            sudo mkdir -p /var/lib/AccountsService/icons /var/lib/AccountsService/users
            sudo cp "$AVATAR_PATH" "/var/lib/AccountsService/icons/$CURRENT_USER"
            sudo chmod 644 "/var/lib/AccountsService/icons/$CURRENT_USER"
            cat <<USER_EOF | sudo tee "/var/lib/AccountsService/users/$CURRENT_USER" >/dev/null
[User]
Icon=/var/lib/AccountsService/icons/$CURRENT_USER
Session=
SystemAccount=false
USER_EOF
            sudo chmod 600 "/var/lib/AccountsService/users/$CURRENT_USER"
        fi

        # Configure greetd
        sudo mkdir -p /etc/greetd
        cat <<'GREETD_EOF' | sudo tee /etc/greetd/config.toml >/dev/null
[terminal]
vt = 1

[default_session]
command = "/usr/bin/noctalia-greeter-session -- --session Umbriel"
user = "greeter"
GREETD_EOF

        # Disable sddm and enable greetd
        sudo systemctl disable sddm.service 2>/dev/null || true
        sudo systemctl enable greetd.service
        echo "[✓] Noctalia Greeter (greetd) configured successfully!"
        ;;
    2)
        echo "[*] Setting up SDDM..."
        sudo pacman -S --needed --noconfirm sddm qt5-graphicaleffects qt5-quickcontrols2 qt5-svg

        if [ -d "$SCRIPT_DIR/configs/sddm" ]; then
            sudo mkdir -p /usr/share/sddm/themes
            sudo rm -rf /usr/share/sddm/themes/simple_sddm_2
            sudo cp -r "$SCRIPT_DIR/configs/sddm" /usr/share/sddm/themes/simple_sddm_2
        fi

        # SDDM cache directory setup
        sudo mkdir -p /var/cache/sddm-wallpaper
        sudo chown -R "${USER:-$(id -un)}:sddm" /var/cache/sddm-wallpaper 2>/dev/null || true
        sudo chmod 2775 /var/cache/sddm-wallpaper

        # Symlinks for dynamic wallpaper & user theme override
        for theme_dir in /usr/share/sddm/themes/simple_sddm_2 /usr/share/sddm/themes/simple-sddm-2; do
            if [ -d "$theme_dir" ]; then
                sudo ln -sf /var/cache/sddm-wallpaper/theme.conf "$theme_dir/theme.conf.user"
                sudo ln -sf /var/cache/sddm-wallpaper/background.png "$theme_dir/Backgrounds/default" 2>/dev/null || true
            fi
        done

        # Configure Polkit authorization rule
        sudo mkdir -p /etc/polkit-1/rules.d
        sudo rm -f /etc/polkit-1/rules.d/50-noctalia-greeter.rules
        cat <<'POLKIT_EOF' | sudo tee /etc/polkit-1/rules.d/50-sddm-wallpaper.rules >/dev/null
/* Polkit rules for SDDM wallpaper switching and desktop authorization */
polkit.addRule(function(action, subject) {
    if (subject.isInGroup("wheel")) {
        if (action.id == "org.freedesktop.accounts.change-own-user-data" ||
            action.id == "org.freedesktop.accounts.user-administration" ||
            action.id == "org.noctalia.greeter.apply-appearance" ||
            action.id.indexOf("org.freedesktop.systemd1.") === 0) {
            return polkit.Result.YES;
        }
    }
});
POLKIT_EOF
        sudo chmod 644 /etc/polkit-1/rules.d/50-sddm-wallpaper.rules

        sudo mkdir -p /etc/sddm.conf.d
        cat <<'SDDM_EOF' | sudo tee /etc/sddm.conf.d/kde_settings.conf >/dev/null
[Theme]
Current=simple_sddm_2
SDDM_EOF

        sudo systemctl disable greetd.service 2>/dev/null || true
        sudo systemctl enable sddm.service
        echo "[✓] SDDM configured successfully!"
        ;;
    3)
        echo "[*] Skipping Display Manager configuration."
        ;;
esac
