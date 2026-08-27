#!/usr/bin/env python3
import os
import sys
import subprocess
import shutil

class PackageManager:
    def __init__(self, pkg_dir=None):
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.pkg_dir = pkg_dir or os.path.join(base_dir, "packages")
        self._official_packages = None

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

    def get_official_packages(self):
        """Get the cached set of all packages available in official pacman sync DBs."""
        if self._official_packages is not None:
            return self._official_packages

        try:
            res = subprocess.run(["pacman", "-Slq"], capture_output=True, text=True, check=False)
            if res.returncode == 0 and res.stdout:
                self._official_packages = set(res.stdout.splitlines())
            else:
                self._official_packages = set()
        except Exception:
            self._official_packages = set()

        return self._official_packages

    def split_packages(self, packages):
        """Accurately partition packages into (pacman_pkgs, aur_pkgs)."""
        official_pkgs = self.get_official_packages()
        aur_list = set(self.read_package_file("aur-list.txt"))
        
        known_aur_keywords = [
            "-git", "-bin", "noctalia", "umbriel", "wallust", "spicetify",
            "bibata", "chrome", "app2unit", "materialyou", "libcava",
            "qtilitools", "ttf-rubik-vf", "ttf-victor-mono", "hyprswitch",
            "wps-office", "ttf-wps-fonts", "simple-sddm-theme"
        ]

        pacman_pkgs = []
        aur_pkgs = []

        for p in packages:
            if not p:
                continue
            # If known AUR package list contains it, or matches known AUR keywords and is not in official pacman
            if official_pkgs:
                if p in official_pkgs and p not in aur_list and not any(k in p for k in ["-git", "noctalia-git", "umbriel-git"]):
                    if p not in pacman_pkgs:
                        pacman_pkgs.append(p)
                else:
                    if p not in aur_pkgs:
                        aur_pkgs.append(p)
            else:
                # Fallback heuristic if pacman -Slq failed
                if p in aur_list or any(k in p for k in known_aur_keywords):
                    if p not in aur_pkgs:
                        aur_pkgs.append(p)
                else:
                    if p not in pacman_pkgs:
                        pacman_pkgs.append(p)

        return pacman_pkgs, aur_pkgs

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
        
        try:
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
        except Exception as e:
            if log_callback: log_callback(f"[✗] Exception installing AUR helper: {e}")
            shutil.rmtree(build_dir, ignore_errors=True)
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
        
        cmd = ["sudo", "pacman", "-S", "--needed", "--noconfirm"] + list(packages)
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

        cmd = [helper, "-S", "--needed", "--noconfirm"] + list(packages)
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)

        for line in proc.stdout:
            line_str = line.strip()
            if line_str and log_callback:
                log_callback(line_str)

        proc.wait()
        
        # If any umbriel package was requested but failed, we will trigger source build in ensure_wm_installed
        return proc.returncode == 0

    def build_umbriel_from_source(self, log_callback=None):
        """Build and install Umbriel Compositor and xdg-desktop-portal-umbriel from source."""
        if log_callback: log_callback("[*] ==========================================================")
        if log_callback: log_callback("[*] Building Umbriel Wayland Compositor & Portal from source...")
        if log_callback: log_callback("[*] ==========================================================")

        # 1. Install build and runtime dependencies
        build_deps = [
            "git", "meson", "ninja", "pkgconf", "nlohmann-json", "tomlplusplus",
            "wayland-protocols", "wlroots0.20", "cairo", "pango", "libdrm",
            "libinput", "libxkbcommon", "pixman", "wayland", "jemalloc",
            "sdbus-cpp", "gtk4", "libpipewire", "egl-gbm", "xdg-desktop-portal"
        ]
        if log_callback: log_callback("[*] Installing build dependencies for Umbriel...")
        self.install_pacman_packages(build_deps, log_callback)

        # 2. Build and install xdg-desktop-portal-umbriel
        portal_dir = "/tmp/xdg-desktop-portal-umbriel-build"
        try:
            if log_callback: log_callback("[*] Building xdg-desktop-portal-umbriel...")
            shutil.rmtree(portal_dir, ignore_errors=True)
            subprocess.run(["git", "clone", "--depth", "1", "https://github.com/noctalia-dev/xdg-desktop-portal-umbriel.git", portal_dir], check=True)
            
            res_setup = subprocess.run(
                ["meson", "setup", f"{portal_dir}/build", portal_dir, "--buildtype=release", "--prefix=/usr", "--libexecdir=lib"],
                capture_output=True, text=True
            )
            if res_setup.returncode != 0 and log_callback:
                log_callback(f"[portal meson setup error] {res_setup.stderr}")

            subprocess.run(["meson", "compile", "-C", f"{portal_dir}/build"], check=True)
            subprocess.run(["sudo", "meson", "install", "-C", f"{portal_dir}/build"], check=True)
            if log_callback: log_callback("[✓] xdg-desktop-portal-umbriel built and installed successfully.")
        except Exception as e:
            if log_callback: log_callback(f"[⚠️] Warning building xdg-desktop-portal-umbriel: {e}")
        finally:
            shutil.rmtree(portal_dir, ignore_errors=True)

        # 3. Build and install umbriel
        umbriel_dir = "/tmp/umbriel-src-build"
        try:
            if log_callback: log_callback("[*] Cloning and building Umbriel Wayland Compositor...")
            shutil.rmtree(umbriel_dir, ignore_errors=True)
            subprocess.run(["git", "clone", "--depth", "1", "--recursive", "https://github.com/noctalia-dev/umbriel.git", umbriel_dir], check=True)
            subprocess.run(["git", "-C", umbriel_dir, "submodule", "update", "--init", "--recursive"], check=True)

            res_setup = subprocess.run(
                ["meson", "setup", f"{umbriel_dir}/build", umbriel_dir, "--buildtype=release", "--prefix=/usr"],
                capture_output=True, text=True
            )
            if res_setup.returncode != 0 and log_callback:
                log_callback(f"[umbriel meson setup error] {res_setup.stderr}")

            subprocess.run(["meson", "compile", "-C", f"{umbriel_dir}/build"], check=True)
            subprocess.run(["sudo", "meson", "install", "-C", f"{umbriel_dir}/build", "--skip-subprojects"], check=True)
            if log_callback: log_callback("[✓] Umbriel Wayland Compositor built and installed successfully.")
        except Exception as e:
            if log_callback: log_callback(f"[✗] Failed to compile Umbriel from source: {e}")
            return False
        finally:
            shutil.rmtree(umbriel_dir, ignore_errors=True)

        # 4. Ensure wayland session desktop file is installed
        self.ensure_umbriel_desktop_session(log_callback)

        # 5. Check if binary is now present
        if shutil.which("umbriel") or os.path.exists("/usr/bin/umbriel"):
            if log_callback: log_callback("[✓] Verified /usr/bin/umbriel binary exists and is executable.")
            return True
        else:
            if log_callback: log_callback("[✗] Umbriel binary could not be found after build.")
            return False

    def ensure_umbriel_desktop_session(self, log_callback=None):
        """Ensure /usr/share/wayland-sessions/umbriel.desktop exists."""
        session_path = "/usr/share/wayland-sessions/umbriel.desktop"
        if not os.path.exists(session_path):
            if log_callback: log_callback("[*] Creating Wayland session file /usr/share/wayland-sessions/umbriel.desktop...")
            subprocess.run(["sudo", "mkdir", "-p", "/usr/share/wayland-sessions"], check=False)
            content = """[Desktop Entry]
Name=Umbriel
Comment=Umbriel Wayland Compositor
Exec=start-umbriel
Type=Application
DesktopNames=Umbriel
"""
            p = subprocess.Popen(["sudo", "tee", session_path], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL)
            p.communicate(input=content.encode())
            subprocess.run(["sudo", "chmod", "644", session_path], check=False)

    def ensure_wm_installed(self, selected_wm="wm-umbriel", log_callback=None):
        """Verify that the selected Window Manager executable and desktop session are present."""
        if selected_wm in ("wm-umbriel", "Umbriel", "umbriel"):
            has_bin = shutil.which("umbriel") is not None or os.path.exists("/usr/bin/umbriel")
            has_session = os.path.exists("/usr/share/wayland-sessions/umbriel.desktop")
            if not has_bin or not has_session:
                if log_callback: log_callback("[!] Umbriel binary or session not found on system. Building from source...")
                return self.build_umbriel_from_source(log_callback)
            else:
                if log_callback: log_callback("[✓] Umbriel Wayland Compositor binary and session are present.")
                self.ensure_umbriel_desktop_session(log_callback)
                return True
        elif selected_wm in ("wm-hyprland", "Hyprland", "hyprland"):
            has_bin = shutil.which("hyprland") is not None or shutil.which("Hyprland") is not None
            if not has_bin:
                if log_callback: log_callback("[*] Installing Hyprland...")
                self.install_pacman_packages(["hyprland", "xdg-desktop-portal-hyprland"], log_callback)
            return True
        elif selected_wm in ("wm-niri", "Niri", "niri"):
            has_bin = shutil.which("niri") is not None
            if not has_bin:
                if log_callback: log_callback("[*] Installing Niri...")
                self.install_aur_packages(["niri-git"], log_callback=log_callback)
            return True
        return True

if __name__ == "__main__":
    pm = PackageManager()
    print("Core packages:", pm.read_package_file("core.txt"))

