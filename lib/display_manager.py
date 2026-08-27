#!/usr/bin/env python3
import os
import sys
import subprocess
import shutil

class DisplayManagerHelper:
    def __init__(self, base_dir=None):
        self.base_dir = base_dir or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.configs_dir = os.path.join(self.base_dir, "configs")

    def get_dm_packages(self, choice):
        """Returns list of packages required for the chosen display manager."""
        if choice == "noctalia-greeter":
            return ["greetd", "noctalia-greeter", "accountsservice", "polkit", "dbus"]
        elif choice == "sddm":
            return ["sddm", "qt5-graphicaleffects", "qt5-quickcontrols2", "qt5-svg"]
        return []

    def setup_display_manager(self, choice, selected_wm="wm-umbriel", log_callback=None):
        """Configure and enable the chosen display manager."""
        if choice == "noctalia-greeter":
            return self.setup_noctalia_greeter(selected_wm, log_callback)
        elif choice == "sddm":
            return self.setup_sddm(log_callback)
        elif choice == "none":
            if log_callback: log_callback("[*] Skipping Display Manager installation (Console login).")
            return True
        return False

    def setup_noctalia_greeter(self, selected_wm="wm-umbriel", log_callback=None):
        """Setup Noctalia Greeter via greetd and accounts-daemon."""
        if log_callback: log_callback("[*] Setting up Noctalia Greeter (greetd)...")

        wm_session_map = {
            "wm-umbriel": "Umbriel",
            "wm-hyprland": "hyprland",
            "wm-niri": "niri",
            "Umbriel": "Umbriel",
            "Hyprland": "hyprland",
            "Niri": "niri"
        }
        session_name = wm_session_map.get(selected_wm, "Umbriel")

        # Ensure wayland session file exists if Umbriel is selected
        if session_name == "Umbriel" and not os.path.exists("/usr/share/wayland-sessions/umbriel.desktop"):
            subprocess.run(["sudo", "mkdir", "-p", "/usr/share/wayland-sessions"], check=False)
            content = "[Desktop Entry]\nName=Umbriel\nComment=Umbriel Wayland Compositor\nExec=start-umbriel\nType=Application\nDesktopNames=Umbriel\n"
            p = subprocess.Popen(["sudo", "tee", "/usr/share/wayland-sessions/umbriel.desktop"], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL)
            p.communicate(input=content.encode())
            subprocess.run(["sudo", "chmod", "644", "/usr/share/wayland-sessions/umbriel.desktop"], check=False)

        # 1. Enable accounts-daemon
        if log_callback: log_callback("[*] Enabling accounts-daemon.service...")
        subprocess.run(["sudo", "systemctl", "enable", "--now", "accounts-daemon.service"], check=False)

        # 2. Setup greeter system dir
        greeter_dir = "/var/lib/noctalia-greeter"
        subprocess.run(["sudo", "mkdir", "-p", greeter_dir], check=False)
        subprocess.run(["sudo", "chown", "-R", "greeter:greeter", greeter_dir], check=False)

        # 3. Deploy declarative greeter.toml
        src_greeter_toml = os.path.join(self.configs_dir, "noctalia-greeter", "greeter.toml")
        if os.path.exists(src_greeter_toml):
            if log_callback: log_callback("[*] Deploying custom greeter.toml...")
            subprocess.run(["sudo", "cp", src_greeter_toml, f"{greeter_dir}/greeter.toml"], check=False)
            subprocess.run(["sudo", "chown", "greeter:greeter", f"{greeter_dir}/greeter.toml"], check=False)
            subprocess.run(["sudo", "chmod", "644", f"{greeter_dir}/greeter.toml"], check=False)

        # 4. Set up user avatar in AccountsService
        current_user = os.environ.get("SUDO_USER") or os.environ.get("USER") or "voidlotus"
        home_dir = os.environ.get("HOME", f"/home/{current_user}")
        avatar_paths = [
            os.path.join(home_dir, "Pictures", "wallpapers", "GlitchLotus.png"),
            os.path.join(self.configs_dir, "wallpapers", "GlitchLotus.png")
        ]
        avatar_src = next((p for p in avatar_paths if os.path.exists(p)), None)

        # 4. Deploy Polkit rule for passwordless greeter appearance sync
        polkit_rule_src = os.path.join(self.configs_dir, "noctalia-greeter", "50-noctalia-greeter.rules")
        if os.path.exists(polkit_rule_src):
            if log_callback: log_callback("[*] Installing Polkit rule for Noctalia greeter sync...")
            subprocess.run(["sudo", "mkdir", "-p", "/etc/polkit-1/rules.d"], check=False)
            subprocess.run(["sudo", "cp", polkit_rule_src, "/etc/polkit-1/rules.d/50-noctalia-greeter.rules"], check=False)
            subprocess.run(["sudo", "chmod", "644", "/etc/polkit-1/rules.d/50-noctalia-greeter.rules"], check=False)

        if avatar_src:
            if log_callback: log_callback(f"[*] Setting up AccountsService avatar for '{current_user}'...")
            subprocess.run(["sudo", "mkdir", "-p", "/var/lib/AccountsService/icons"], check=False)
            subprocess.run(["sudo", "mkdir", "-p", "/var/lib/AccountsService/users"], check=False)
            icon_dst = f"/var/lib/AccountsService/icons/{current_user}"
            subprocess.run(["sudo", "cp", avatar_src, icon_dst], check=False)
            subprocess.run(["sudo", "chmod", "644", icon_dst], check=False)

            user_meta = f"[User]\nIcon={icon_dst}\nSession=\nSystemAccount=false\n"
            meta_path = f"/var/lib/AccountsService/users/{current_user}"
            p = subprocess.Popen(["sudo", "tee", meta_path], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL)
            p.communicate(input=user_meta.encode())
            subprocess.run(["sudo", "chmod", "600", meta_path], check=False)

        # 5. Configure /etc/greetd/config.toml
        if log_callback: log_callback(f"[*] Writing /etc/greetd/config.toml with default session '{session_name}'...")
        subprocess.run(["sudo", "mkdir", "-p", "/etc/greetd"], check=False)
        greetd_conf = f"""[terminal]
vt = 1

[default_session]
command = "/usr/bin/noctalia-greeter-session -- --session {session_name}"
user = "greeter"
"""
        p = subprocess.Popen(["sudo", "tee", "/etc/greetd/config.toml"], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL)
        p.communicate(input=greetd_conf.encode())

        # 6. Disable competing DMs and enable greetd
        subprocess.run(["sudo", "systemctl", "disable", "sddm.service"], stderr=subprocess.DEVNULL, check=False)
        subprocess.run(["sudo", "systemctl", "disable", "gdm.service"], stderr=subprocess.DEVNULL, check=False)
        subprocess.run(["sudo", "systemctl", "disable", "lightdm.service"], stderr=subprocess.DEVNULL, check=False)
        subprocess.run(["sudo", "systemctl", "enable", "greetd.service"], check=False)

        if log_callback: log_callback("[✓] Noctalia Greeter (greetd) enabled successfully.")
        return True

    def setup_sddm(self, log_callback=None):
        """Setup SDDM with simple_sddm_2 theme."""
        if log_callback: log_callback("[*] Setting up SDDM Display Manager...")

        # 1. Deploy SDDM Theme if available
        sddm_theme_dir = os.path.join(self.configs_dir, "sddm")
        if os.path.exists(sddm_theme_dir):
            if log_callback: log_callback("[*] Deploying SDDM custom theme...")
            subprocess.run(["sudo", "mkdir", "-p", "/usr/share/sddm/themes"], check=False)
            subprocess.run(["sudo", "rm", "-rf", "/usr/share/sddm/themes/simple_sddm_2"], check=False)
            subprocess.run(["sudo", "cp", "-r", sddm_theme_dir, "/usr/share/sddm/themes/simple_sddm_2"], check=False)

        # 2. Configure SDDM default theme
        subprocess.run(["sudo", "mkdir", "-p", "/etc/sddm.conf.d"], check=False)
        sddm_conf = "[Theme]\nCurrent=simple_sddm_2\n"
        p = subprocess.Popen(["sudo", "tee", "/etc/sddm.conf.d/kde_settings.conf"], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL)
        p.communicate(input=sddm_conf.encode())

        # 3. Disable competing DMs and enable SDDM
        subprocess.run(["sudo", "systemctl", "disable", "greetd.service"], stderr=subprocess.DEVNULL, check=False)
        subprocess.run(["sudo", "systemctl", "disable", "gdm.service"], stderr=subprocess.DEVNULL, check=False)
        subprocess.run(["sudo", "systemctl", "disable", "lightdm.service"], stderr=subprocess.DEVNULL, check=False)
        subprocess.run(["sudo", "systemctl", "enable", "sddm.service"], check=False)

        if log_callback: log_callback("[✓] SDDM Display Manager enabled successfully.")
        return True
