#!/usr/bin/env python3
import os
import sys
import subprocess
import shutil

class PackageManager:
    def __init__(self, pkg_dir=None):
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.pkg_dir = pkg_dir or os.path.join(base_dir, "packages")

    def read_package_file(self, filename):
        """Read lines from a package list file, filtering comments and empty lines."""
        filepath = os.path.join(self.pkg_dir, filename) if not os.path.isabs(filename) else filename
        if not os.path.exists(filepath):
            return []
        
        packages = []
        with open(filepath, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#"):
                    packages.append(line)
        return packages

    def get_installed_aur_helper(self):
        """Check if yay or paru is installed."""
        if shutil.which("yay"):
            return "yay"
        if shutil.which("paru"):
            return "paru"
        return None

    def install_aur_helper(self, choice="yay", log_callback=None):
        """Install yay-bin or paru-bin if no AUR helper exists."""
        current = self.get_installed_aur_helper()
        if current:
            if log_callback: log_callback(f"[✓] AUR helper '{current}' is already installed.")
            return current

        if log_callback: log_callback(f"[*] Installing AUR helper '{choice}'...")

        build_dir = f"/tmp/aur-build-{choice}"
        shutil.rmtree(build_dir, ignore_errors=True)
        os.makedirs(build_dir, exist_ok=True)

        repo_url = "https://aur.archlinux.org/yay-bin.git" if choice == "yay" else "https://aur.archlinux.org/paru-bin.git"
        
        cmd_clone = ["git", "clone", repo_url, build_dir]
        subprocess.run(cmd_clone, check=True)

        cmd_make = ["makepkg", "-si", "--noconfirm"]
        res = subprocess.run(cmd_make, cwd=build_dir, capture_output=True, text=True)

        shutil.rmtree(build_dir, ignore_errors=True)

        if res.returncode == 0:
            if log_callback: log_callback(f"[✓] AUR helper '{choice}' installed successfully.")
            return choice
        else:
            if log_callback: log_callback(f"[✗] Failed to install AUR helper '{choice}': {res.stderr}")
            return None

    def enable_parallel_downloads(self, log_callback=None):
        """Enable ParallelDownloads = 10 and Color in pacman.conf."""
        pacman_conf = "/etc/pacman.conf"
        if not os.path.exists(pacman_conf):
            return

        if log_callback: log_callback("[*] Optimizing /etc/pacman.conf (ParallelDownloads & Color)...")

        cmd = [
            "sudo", "sed", "-i",
            "-e", "s/#Color/Color/",
            "-e", "s/#ParallelDownloads = 5/ParallelDownloads = 10/",
            pacman_conf
        ]
        subprocess.run(cmd, check=False)

    def install_pacman_packages(self, packages, log_callback=None):
        """Install list of packages using pacman."""
        if not packages:
            return True

        if log_callback: log_callback(f"[*] Installing {len(packages)} pacman packages...")
        
        cmd = ["sudo", "pacman", "-S", "--needed", "--noconfirm"] + packages
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)

        for line in proc.stdout:
            line_str = line.strip()
            if line_str and log_callback:
                log_callback(line_str)

        proc.wait()
        return proc.returncode == 0

    def install_aur_packages(self, packages, helper="yay", log_callback=None):
        """Install list of packages using AUR helper."""
        if not packages:
            return True

        helper = helper or self.get_installed_aur_helper() or "yay"
        if log_callback: log_callback(f"[*] Installing {len(packages)} AUR packages using {helper}...")

        cmd = [helper, "-S", "--needed", "--noconfirm"] + packages
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)

        for line in proc.stdout:
            line_str = line.strip()
            if line_str and log_callback:
                log_callback(line_str)

        proc.wait()
        return proc.returncode == 0

if __name__ == "__main__":
    pm = PackageManager()
    print("Core packages:", pm.read_package_file("core.txt"))
