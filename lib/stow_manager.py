#!/usr/bin/env python3
import os
import sys
import subprocess
import shutil
import datetime

class StowManager:
    def __init__(self, stow_dir=None, target_dir=None):
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.stow_dir = stow_dir or os.path.join(base_dir, "stow")
        self.target_dir = target_dir or os.environ.get("HOME", "/home/" + os.environ.get("USER", ""))

    def is_stow_installed(self):
        """Check if gnu stow executable is installed."""
        return shutil.which("stow") is not None

    def list_available_packages(self):
        """Returns list of stow package folders."""
        if not os.path.exists(self.stow_dir):
            return []
        return [
            d for d in os.listdir(self.stow_dir)
            if os.path.isdir(os.path.join(self.stow_dir, d))
        ]

    def backup_conflicts(self, package_name, log_callback=None):
        """Back up conflicting non-symlink directories and files before stowing."""
        pkg_path = os.path.join(self.stow_dir, package_name)
        if not os.path.exists(pkg_path):
            return

        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        protected_containers = {".config", ".local", ".local/bin", "Pictures", "Pictures/wallpapers"}

        # Check top-level items inside package (e.g. .config/alacritty, .bashrc, etc.)
        for root, dirs, files in os.walk(pkg_path):
            rel_path = os.path.relpath(root, pkg_path)
            if rel_path == "." or rel_path in protected_containers:
                continue

            target_path = os.path.join(self.target_dir, rel_path)
            if os.path.exists(target_path) and not os.path.islink(target_path):
                # If target is a directory containing unmanaged files, backup the whole directory
                if os.path.isdir(target_path) and rel_path not in protected_containers:
                    backup_path = f"{target_path}.bak-{timestamp}"
                    msg = f"Backing up existing directory: {target_path} -> {backup_path}"
                    if log_callback: log_callback(msg)
                    else: print(msg)
                    shutil.move(target_path, backup_path)
                elif os.path.isfile(target_path):
                    backup_path = f"{target_path}.bak-{timestamp}"
                    msg = f"Backing up existing file: {target_path} -> {backup_path}"
                    if log_callback: log_callback(msg)
                    else: print(msg)
                    shutil.move(target_path, backup_path)

    def stow_package(self, package_name, log_callback=None):
        """Stow a package into the target directory."""
        if not self.is_stow_installed():
            msg = "[!] GNU Stow is not installed. Installing Stow first..."
            if log_callback: log_callback(msg)
            subprocess.run(["sudo", "pacman", "-S", "--needed", "--noconfirm", "stow"], check=True)

        self.backup_conflicts(package_name, log_callback)

        cmd = [
            "stow",
            "-v",
            "--adopt",
            "-R",
            "-d", self.stow_dir,
            "-t", self.target_dir,
            package_name
        ]

        if log_callback:
            log_callback(f"Running: {' '.join(cmd)}")

        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode == 0:
            msg = f"[✓] Successfully stowed package: {package_name}"
            if log_callback: log_callback(msg)
            return True, res.stdout
        else:
            msg = f"[✗] Failed to stow {package_name}: {res.stderr}"
            if log_callback: log_callback(msg)
            return False, res.stderr

    def replace_home_placeholders(self, log_callback=None):
        """Replace {{HOME}} placeholders in home directory config files."""
        home = self.target_dir
        config_dir = os.path.join(home, ".config")
        if not os.path.exists(config_dir):
            return

        if log_callback: log_callback("Replacing {{HOME}} placeholders in deployed dotfiles...")

        for root, dirs, files in os.walk(config_dir):
            for file in files:
                filepath = os.path.join(root, file)
                try:
                    with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
                        content = f.read()
                    
                    changed = False
                    new_content = content
                    if "{{HOME}}" in new_content:
                        new_content = new_content.replace("{{HOME}}", home)
                        changed = True
                    if "/home/voidlotus" in new_content and home != "/home/voidlotus":
                        new_content = new_content.replace("/home/voidlotus", home)
                        changed = True

                    if changed:
                        with open(filepath, "w", encoding="utf-8") as f:
                            f.write(new_content)
                        if log_callback: log_callback(f"Substituted home placeholders in {file}")
                except Exception:
                    pass


if __name__ == "__main__":
    sm = StowManager()
    print("Available stow packages:", sm.list_available_packages())
