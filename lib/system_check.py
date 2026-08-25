#!/usr/bin/env python3
import os
import sys
import shutil
import urllib.request
import platform

def check_os():
    """Verify running on Arch Linux or Arch-based distro."""
    if os.path.exists("/etc/arch-release"):
        return True, "Arch Linux detected"
    if os.path.exists("/etc/os-release"):
        with open("/etc/os-release") as f:
            content = f.read().lower()
            if "arch" in content or "cachyos" in content or "manjaro" in content or "endeavouros" in content:
                return True, "Arch-based distribution detected"
    return False, "Non-Arch distribution detected"

def check_user():
    """Verify script is run as normal user (not root, but with sudo rights)."""
    if os.geteuid() == 0:
        return False, "Installer should NOT be run as root directly. Run as a normal user with sudo privileges."
    return True, f"Running as user '{os.environ.get('USER', 'unknown')}'"

def check_internet():
    """Test internet connection to Arch repositories."""
    try:
        urllib.request.urlopen("https://archlinux.org", timeout=5)
        return True, "Internet connection active"
    except Exception:
        return False, "No internet connection detected (archlinux.org unreachable)"

def check_disk_space(target_path="/"):
    """Check available disk space in GB."""
    total, used, free = shutil.disk_usage(target_path)
    free_gb = free / (1024 ** 3)
    if free_gb >= 10:
        return True, f"{free_gb:.1f} GB available disk space"
    return False, f"Low disk space: {free_gb:.1f} GB available (minimum 10 GB recommended)"

def get_system_summary():
    """Returns a dictionary of all system checks."""
    return {
        "os": check_os(),
        "user": check_user(),
        "internet": check_internet(),
        "disk": check_disk_space()
    }

if __name__ == "__main__":
    for key, (status, msg) in get_system_summary().items():
        symbol = "✓" if status else "✗"
        print(f"[{symbol}] {key.upper()}: {msg}")
