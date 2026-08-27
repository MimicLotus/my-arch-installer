#!/usr/bin/env python3
import os
import sys
import threading
import time

# Dynamic Qt Import supporting PySide6, PyQt6, PyQt5
QtModule = None
try:
    from PyQt5 import QtWidgets, QtCore, QtGui
    QtModule = "PyQt5"
except ImportError:
    try:
        from PyQt6 import QtWidgets, QtCore, QtGui
        QtModule = "PyQt6"
    except ImportError:
        try:
            from PySide6 import QtWidgets, QtCore, QtGui
            QtModule = "PySide6"
        except ImportError:
            print("[!] Qt (PyQt5, PyQt6, or PySide6) is not installed. Installing python-pyqt5 via pacman...")
            import subprocess
            subprocess.run(["sudo", "pacman", "-S", "--needed", "--noconfirm", "python-pyqt5"], check=True)
            from PyQt5 import QtWidgets, QtCore, QtGui
            QtModule = "PyQt5"

from lib.system_check import get_system_summary
from lib.package_manager import PackageManager
from lib.stow_manager import StowManager
from lib.cac_setup import setup_cac
from lib.display_manager import DisplayManagerHelper

# Custom Dark Theme Stylesheet (Calamares style)
DARK_STYLE = """
QMainWindow, QDialog {
    background-color: #141419;
    color: #E8E8EA;
    font-family: 'Inter', 'Segoe UI', 'Sans-Serif';
    font-size: 13px;
}

QWidget#sidebar {
    background-color: #1A1A22;
    border-right: 1px solid #282834;
    min-width: 210px;
    max-width: 210px;
}

QLabel#sidebarHeader {
    color: #7AA3FF;
    font-size: 16px;
    font-weight: bold;
    padding: 18px 12px 10px 12px;
}

QListWidget#stepList {
    background-color: transparent;
    border: none;
    outline: none;
    padding-top: 10px;
}

QListWidget#stepList::item {
    color: #8A8A98;
    font-size: 13px;
    font-weight: 500;
    padding: 12px 16px;
    border-left: 3px solid transparent;
    margin-bottom: 4px;
}

QListWidget#stepList::item:selected {
    color: #FFFFFF;
    background-color: #22222E;
    border-left: 3px solid #7AA3FF;
    font-weight: bold;
}

QGroupBox {
    background-color: #1C1C26;
    border: 1px solid #2B2B3A;
    border-radius: 8px;
    margin-top: 12px;
    padding: 16px;
    font-weight: bold;
    color: #7AA3FF;
}

QGroupBox::title {
    subcontrol-origin: margin;
    left: 10px;
    padding: 0 5px;
}

QRadioButton, QCheckBox {
    color: #E8E8EA;
    spacing: 8px;
    font-size: 13px;
    padding: 4px;
}

QRadioButton::indicator, QCheckBox::indicator {
    width: 18px;
    height: 18px;
    border-radius: 4px;
    border: 1px solid #4A4A60;
    background-color: #141419;
}

QRadioButton::indicator:checked, QCheckBox::indicator:checked {
    background-color: #7AA3FF;
    border-color: #7AA3FF;
}

QPushButton {
    background-color: #2A2A3A;
    color: #FFFFFF;
    border: 1px solid #3F3F54;
    border-radius: 6px;
    padding: 8px 18px;
    font-size: 13px;
    font-weight: 600;
}

QPushButton:hover {
    background-color: #38384D;
    border-color: #7AA3FF;
}

QPushButton#btnPrimary {
    background-color: #3B72EC;
    border-color: #4C82F7;
    color: #FFFFFF;
}

QPushButton#btnPrimary:hover {
    background-color: #4C82F7;
}

QProgressBar {
    border: 1px solid #2B2B3A;
    border-radius: 6px;
    text-align: center;
    background-color: #1C1C26;
    color: #FFFFFF;
    font-weight: bold;
    height: 22px;
}

QProgressBar::chunk {
    background-color: #3B72EC;
    border-radius: 5px;
}

QTextEdit#logOutput {
    background-color: #0F0F14;
    color: #00FF9D;
    font-family: 'JetBrains Mono', 'Fira Code', 'Monospace';
    font-size: 12px;
    border: 1px solid #2B2B3A;
    border-radius: 6px;
    padding: 8px;
}
"""

class InstallerWindow(QtWidgets.QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Arch System Replicator & Setup Wizard")
        self.resize(960, 650)
        self.setStyleSheet(DARK_STYLE)

        self.pm = PackageManager()
        self.sm = StowManager()
        self.dm = DisplayManagerHelper()

        # Selected state
        self.is_vanilla = False
        self.selected_wm = "wm-umbriel"
        self.selected_dm = "noctalia-greeter"
        self.selected_packages = set()
        self.selected_stow_modules = set()
        self.aur_helper = "yay"

        self.init_ui()

    def init_ui(self):
        main_widget = QtWidgets.QWidget()
        self.setCentralWidget(main_widget)
        main_layout = QtWidgets.QHBoxLayout(main_widget)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # 1. Sidebar
        sidebar = QtWidgets.QWidget()
        sidebar.setObjectName("sidebar")
        sidebar_layout = QtWidgets.QVBoxLayout(sidebar)
        sidebar_layout.setContentsMargins(0, 0, 0, 0)

        header = QtWidgets.QLabel("Arch Replicator")
        header.setObjectName("sidebarHeader")
        sidebar_layout.addWidget(header)

        self.step_list = QtWidgets.QListWidget()
        self.step_list.setObjectName("stepList")
        steps = [
            "1. Welcome & Profile",
            "2. Window Manager",
            "3. Display Manager",
            "4. Package Selection",
            "5. Dotfiles & Stow",
            "6. Review Summary",
            "7. Installation",
            "8. Complete"
        ]
        for s in steps:
            self.step_list.addItem(s)
        self.step_list.setCurrentRow(0)
        self.step_list.setEnabled(False)
        sidebar_layout.addWidget(self.step_list)
        sidebar_layout.addStretch()

        main_layout.addWidget(sidebar)

        # 2. Content Area
        content_area = QtWidgets.QWidget()
        content_layout = QtWidgets.QVBoxLayout(content_area)
        content_layout.setContentsMargins(24, 24, 24, 24)

        self.stack = QtWidgets.QStackedWidget()
        
        # Build Pages
        self.page_welcome = self.create_page_welcome()
        self.page_wm = self.create_page_wm()
        self.page_dm = self.create_page_dm()
        self.page_packages = self.create_page_packages()
        self.page_stow = self.create_page_stow()
        self.page_summary = self.create_page_summary()
        self.page_install = self.create_page_install()
        self.page_complete = self.create_page_complete()

        self.stack.addWidget(self.page_welcome)
        self.stack.addWidget(self.page_wm)
        self.stack.addWidget(self.page_dm)
        self.stack.addWidget(self.page_packages)
        self.stack.addWidget(self.page_stow)
        self.stack.addWidget(self.page_summary)
        self.stack.addWidget(self.page_install)
        self.stack.addWidget(self.page_complete)

        content_layout.addWidget(self.stack)

        # Navigation Buttons Footer
        nav_layout = QtWidgets.QHBoxLayout()
        self.btn_back = QtWidgets.QPushButton("← Back")
        self.btn_back.clicked.connect(self.go_back)
        self.btn_next = QtWidgets.QPushButton("Next →")
        self.btn_next.setObjectName("btnPrimary")
        self.btn_next.clicked.connect(self.go_next)

        nav_layout.addWidget(self.btn_back)
        nav_layout.addStretch()
        nav_layout.addWidget(self.btn_next)

        content_layout.addLayout(nav_layout)
        main_layout.addWidget(content_area)

        self.update_nav_buttons()

    # --- Page Creators ---

    def create_page_welcome(self):
        page = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(page)

        title = QtWidgets.QLabel("Welcome to Arch System Replicator")
        title.setStyleSheet("font-size: 22px; font-weight: bold; color: #7AA3FF;")
        layout.addWidget(title)

        desc = QtWidgets.QLabel("Choose an installation profile and verify your environment before continuing.")
        desc.setWordWrap(True)
        desc.setStyleSheet("color: #A0A0B0; margin-bottom: 10px;")
        layout.addWidget(desc)

        # Installation Profile Selection Group
        profile_group = QtWidgets.QGroupBox("Installation Profile")
        p_layout = QtWidgets.QVBoxLayout(profile_group)

        self.rb_profile_full = QtWidgets.QRadioButton("Full Custom Profile (Recommended)")
        self.rb_profile_full.setChecked(True)
        lbl_pf = QtWidgets.QLabel("  Installs packages, deploys tailored dotfiles with GNU Stow, enables dynamic theming, blur shaders, and custom shell configs.")
        lbl_pf.setStyleSheet("color: #8A8A98; margin-left: 24px; margin-bottom: 6px;")

        self.rb_profile_vanilla = QtWidgets.QRadioButton("Vanilla Profile (Packages Only)")
        lbl_pv = QtWidgets.QLabel("  Installs official/AUR packages only. Does NOT copy or stow dotfiles to $HOME, leaving user configurations completely clean.")
        lbl_pv.setStyleSheet("color: #8A8A98; margin-left: 24px;")

        self.rb_profile_full.toggled.connect(self.on_profile_toggled)

        p_layout.addWidget(self.rb_profile_full)
        p_layout.addWidget(lbl_pf)
        p_layout.addWidget(self.rb_profile_vanilla)
        p_layout.addWidget(lbl_pv)
        layout.addWidget(profile_group)

        # System Environment Check Group
        env_group = QtWidgets.QGroupBox("System Environment Check")
        g_layout = QtWidgets.QVBoxLayout(env_group)

        checks = get_system_summary()
        for key, (status, msg) in checks.items():
            icon = "✓" if status else "⚠️"
            color = "#5FA172" if status else "#F5C96B"
            lbl = QtWidgets.QLabel(f"<span style='color:{color}; font-weight:bold;'>[{icon}] {key.upper()}</span>: {msg}")
            g_layout.addWidget(lbl)

        layout.addWidget(env_group)
        layout.addStretch()
        return page

    def on_profile_toggled(self):
        self.is_vanilla = self.rb_profile_vanilla.isChecked()
        if hasattr(self, 'cb_stow_common'):
            stow_enabled = not self.is_vanilla
            self.cb_stow_common.setEnabled(stow_enabled)
            self.cb_stow_shell.setEnabled(stow_enabled)
            self.cb_stow_wm.setEnabled(stow_enabled)
            self.cb_stow_noctalia.setEnabled(stow_enabled)
            self.cb_stow_bin.setEnabled(stow_enabled)
            self.cb_stow_wallpapers.setEnabled(stow_enabled)

    def create_page_wm(self):
        page = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(page)

        title = QtWidgets.QLabel("Select Window Manager / Wayland Compositor")
        title.setStyleSheet("font-size: 20px; font-weight: bold; color: #7AA3FF;")
        layout.addWidget(title)

        desc = QtWidgets.QLabel("Choose the primary Window Manager to install.")
        desc.setWordWrap(True)
        desc.setStyleSheet("color: #A0A0B0; margin-bottom: 10px;")
        layout.addWidget(desc)

        self.wm_group_btn = QtWidgets.QButtonGroup(page)

        self.rb_umbriel = QtWidgets.QRadioButton("Umbriel Wayland Compositor (Recommended)")
        self.rb_umbriel.setChecked(True)
        lbl_u = QtWidgets.QLabel("  Modern scrolling Wayland compositor with Noctalia shell integration, keybind overlays, and dynamic theming.")
        lbl_u.setStyleSheet("color: #8A8A98; margin-left: 24px; margin-bottom: 8px;")

        self.rb_hyprland = QtWidgets.QRadioButton("Hyprland")
        lbl_h = QtWidgets.QLabel("  Dynamic tiling Wayland compositor with smooth fluid animations, hyprlock, hypridle, and waybar.")
        lbl_h.setStyleSheet("color: #8A8A98; margin-left: 24px; margin-bottom: 8px;")

        self.rb_niri = QtWidgets.QRadioButton("Niri")
        lbl_n = QtWidgets.QLabel("  Scrollable tiling Wayland compositor focused on horizontal workspace strips.")
        lbl_n.setStyleSheet("color: #8A8A98; margin-left: 24px;")

        self.wm_group_btn.addButton(self.rb_umbriel, 1)
        self.wm_group_btn.addButton(self.rb_hyprland, 2)
        self.wm_group_btn.addButton(self.rb_niri, 3)

        group = QtWidgets.QGroupBox("Available Compositors")
        g_layout = QtWidgets.QVBoxLayout(group)
        g_layout.addWidget(self.rb_umbriel)
        g_layout.addWidget(lbl_u)
        g_layout.addWidget(self.rb_hyprland)
        g_layout.addWidget(lbl_h)
        g_layout.addWidget(self.rb_niri)
        g_layout.addWidget(lbl_n)

        layout.addWidget(group)
        layout.addStretch()
        return page

    def create_page_dm(self):
        page = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(page)

        title = QtWidgets.QLabel("Select Display Manager & Login Greeter")
        title.setStyleSheet("font-size: 20px; font-weight: bold; color: #7AA3FF;")
        layout.addWidget(title)

        desc = QtWidgets.QLabel("Choose your preferred graphical login manager / greeter:")
        desc.setStyleSheet("color: #A0A0B0; margin-bottom: 10px;")
        layout.addWidget(desc)

        group = QtWidgets.QGroupBox("Display Manager Options")
        g_layout = QtWidgets.QVBoxLayout(group)

        self.rb_dm_noctalia = QtWidgets.QRadioButton("Noctalia Greeter (greetd) (Recommended)")
        self.rb_dm_noctalia.setChecked(True)
        lbl_ng = QtWidgets.QLabel("  Modern greetd frontend with frosted Gaussian blur, translucency, user avatar integration, and seamless Umbriel auto-dispatch.")
        lbl_ng.setStyleSheet("color: #8A8A98; margin-left: 24px; margin-bottom: 8px;")

        self.rb_dm_sddm = QtWidgets.QRadioButton("SDDM (Simple SDDM 2 Theme)")
        lbl_sddm = QtWidgets.QLabel("  Standard Simple Desktop Display Manager with simple_sddm_2 theme customization.")
        lbl_sddm.setStyleSheet("color: #8A8A98; margin-left: 24px; margin-bottom: 8px;")

        self.rb_dm_none = QtWidgets.QRadioButton("None / Console Login")
        lbl_none = QtWidgets.QLabel("  Skip display manager installation; boot directly to a standard TTY login prompt.")
        lbl_none.setStyleSheet("color: #8A8A98; margin-left: 24px;")

        g_layout.addWidget(self.rb_dm_noctalia)
        g_layout.addWidget(lbl_ng)
        g_layout.addWidget(self.rb_dm_sddm)
        g_layout.addWidget(lbl_sddm)
        g_layout.addWidget(self.rb_dm_none)
        g_layout.addWidget(lbl_none)

        layout.addWidget(group)
        layout.addStretch()
        return page

    def create_page_packages(self):
        page = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(page)

        title = QtWidgets.QLabel("Optional Package Selection")
        title.setStyleSheet("font-size: 20px; font-weight: bold; color: #7AA3FF;")
        layout.addWidget(title)

        # Presets Bar
        preset_layout = QtWidgets.QHBoxLayout()
        lbl_p = QtWidgets.QLabel("Presets:")
        btn_preset_min = QtWidgets.QPushButton("Minimal Base")
        btn_preset_rec = QtWidgets.QPushButton("Recommended")
        btn_preset_full = QtWidgets.QPushButton("Select All")

        btn_preset_min.clicked.connect(lambda: self.set_package_preset("minimal"))
        btn_preset_rec.clicked.connect(lambda: self.set_package_preset("recommended"))
        btn_preset_full.clicked.connect(lambda: self.set_package_preset("all"))

        preset_layout.addWidget(lbl_p)
        preset_layout.addWidget(btn_preset_min)
        preset_layout.addWidget(btn_preset_rec)
        preset_layout.addWidget(btn_preset_full)
        preset_layout.addStretch()
        layout.addLayout(preset_layout)

        # Tree Checkboxes
        self.pkg_tree = QtWidgets.QTreeWidget()
        self.pkg_tree.setHeaderLabels(["Category / Package", "Source"])
        self.pkg_tree.setColumnWidth(0, 450)
        self.pkg_tree.setStyleSheet("QTreeWidget { background-color: #1C1C26; border: 1px solid #2B2B3A; border-radius: 6px; color: #E8E8EA; }")

        self.pkg_categories = {
            "🌐 Web Browsers": ("optional-browsers.txt", True),
            "🎬 Media & Audio": ("optional-media.txt", True),
            "⌨️ Command-Line Utilities": ("optional-cli.txt", True),
            "📄 Office & Productivity": ("optional-office.txt", True),
            "🛠️ Development Tools": ("optional-dev.txt", True),
            "💾 System Maintenance": ("optional-system.txt", False),
            "🎨 Appearance & Fonts": ("optional-fonts.txt", True),
            "💳 DoD CAC Reader Support": ("optional-cac.txt", False),
        }

        self.pkg_items_map = {}

        for cat_name, (fname, default_on) in self.pkg_categories.items():
            cat_item = QtWidgets.QTreeWidgetItem(self.pkg_tree, [cat_name, "Group"])
            cat_item.setCheckState(0, QtCore.Qt.CheckState.Checked if default_on else QtCore.Qt.CheckState.Unchecked)

            pkgs = self.pm.read_package_file(fname)
            for pkg in pkgs:
                src = "AUR" if any(a in pkg for a in ["-git", "-bin", "noctalia", "spicetify", "wallust", "bibata", "chrome"]) else "Pacman"
                child = QtWidgets.QTreeWidgetItem(cat_item, [pkg, src])
                child.setCheckState(0, QtCore.Qt.CheckState.Checked if default_on else QtCore.Qt.CheckState.Unchecked)
                self.pkg_items_map[pkg] = child

        layout.addWidget(self.pkg_tree)
        return page

    def create_page_stow(self):
        page = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(page)

        title = QtWidgets.QLabel("Dotfiles & GNU Stow Modules")
        title.setStyleSheet("font-size: 20px; font-weight: bold; color: #7AA3FF;")
        layout.addWidget(title)

        self.lbl_stow_desc = QtWidgets.QLabel("Select dotfile modules to deploy using GNU Stow into your home directory:")
        self.lbl_stow_desc.setStyleSheet("color: #A0A0B0;")
        layout.addWidget(self.lbl_stow_desc)

        group = QtWidgets.QGroupBox("Stow Modules")
        g_layout = QtWidgets.QVBoxLayout(group)

        self.cb_stow_common = QtWidgets.QCheckBox("common (Alacritty, Ghostty, Foot, Btop, Rofi, Waybar, Wallust, SwayNC)")
        self.cb_stow_common.setChecked(True)
        self.cb_stow_shell = QtWidgets.QCheckBox("shell (.bashrc, .zshrc, shell aliases & zsh themes)")
        self.cb_stow_shell.setChecked(True)
        self.cb_stow_wm = QtWidgets.QCheckBox("Window Manager Dotfiles (Selected WM config)")
        self.cb_stow_wm.setChecked(True)
        self.cb_stow_noctalia = QtWidgets.QCheckBox("noctalia (Noctalia desktop shell configuration)")
        self.cb_stow_noctalia.setChecked(True)
        self.cb_stow_bin = QtWidgets.QCheckBox("bin (Custom user scripts in ~/.local/bin/)")
        self.cb_stow_bin.setChecked(True)
        self.cb_stow_wallpapers = QtWidgets.QCheckBox("wallpapers (Collection in ~/Pictures/wallpapers/)")
        self.cb_stow_wallpapers.setChecked(True)

        g_layout.addWidget(self.cb_stow_common)
        g_layout.addWidget(self.cb_stow_shell)
        g_layout.addWidget(self.cb_stow_wm)
        g_layout.addWidget(self.cb_stow_noctalia)
        g_layout.addWidget(self.cb_stow_bin)
        g_layout.addWidget(self.cb_stow_wallpapers)

        layout.addWidget(group)

        # AUR Helper Selection
        aur_group = QtWidgets.QGroupBox("AUR Helper Selection")
        a_layout = QtWidgets.QHBoxLayout(aur_group)
        self.rb_yay = QtWidgets.QRadioButton("yay (Recommended)")
        self.rb_yay.setChecked(True)
        self.rb_paru = QtWidgets.QRadioButton("paru")
        a_layout.addWidget(self.rb_yay)
        a_layout.addWidget(self.rb_paru)

        layout.addWidget(aur_group)
        layout.addStretch()
        return page

    def create_page_summary(self):
        page = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(page)

        title = QtWidgets.QLabel("Review Installation Summary")
        title.setStyleSheet("font-size: 20px; font-weight: bold; color: #7AA3FF;")
        layout.addWidget(title)

        self.lbl_summary_profile = QtWidgets.QLabel()
        self.lbl_summary_wm = QtWidgets.QLabel()
        self.lbl_summary_dm = QtWidgets.QLabel()
        self.lbl_summary_pkgs = QtWidgets.QLabel()
        self.lbl_summary_stow = QtWidgets.QLabel()
        self.lbl_summary_aur = QtWidgets.QLabel()

        group = QtWidgets.QGroupBox("Selected Configuration")
        g_layout = QtWidgets.QVBoxLayout(group)
        g_layout.addWidget(self.lbl_summary_profile)
        g_layout.addWidget(self.lbl_summary_wm)
        g_layout.addWidget(self.lbl_summary_dm)
        g_layout.addWidget(self.lbl_summary_pkgs)
        g_layout.addWidget(self.lbl_summary_stow)
        g_layout.addWidget(self.lbl_summary_aur)

        layout.addWidget(group)

        warn = QtWidgets.QLabel("Click 'Install Now' to begin installation.")
        warn.setStyleSheet("color: #F5C96B; margin-top: 10px;")
        layout.addWidget(warn)

        layout.addStretch()
        return page

    def create_page_install(self):
        page = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(page)

        title = QtWidgets.QLabel("Installing System Components...")
        title.setStyleSheet("font-size: 20px; font-weight: bold; color: #7AA3FF;")
        layout.addWidget(title)

        self.progress_bar = QtWidgets.QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        layout.addWidget(self.progress_bar)

        self.lbl_status = QtWidgets.QLabel("Preparing task queue...")
        self.lbl_status.setStyleSheet("font-weight: bold; margin-top: 5px;")
        layout.addWidget(self.lbl_status)

        self.log_text = QtWidgets.QTextEdit()
        self.log_text.setObjectName("logOutput")
        self.log_text.setReadOnly(True)
        layout.addWidget(self.log_text)

        return page

    def create_page_complete(self):
        page = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(page)

        title = QtWidgets.QLabel("🎉 Installation Completed Successfully!")
        title.setStyleSheet("font-size: 22px; font-weight: bold; color: #5FA172;")
        layout.addWidget(title)

        desc = QtWidgets.QLabel("Your Arch Linux system installation is complete!\n\nIt is highly recommended to reboot your system now to start your new environment.")
        desc.setStyleSheet("font-size: 14px; color: #E8E8EA; margin-top: 15px;")
        desc.setWordWrap(True)
        layout.addWidget(desc)

        btn_reboot = QtWidgets.QPushButton("Reboot System Now")
        btn_reboot.setObjectName("btnPrimary")
        btn_reboot.setStyleSheet("font-size: 15px; padding: 12px 24px;")
        btn_reboot.clicked.connect(self.reboot_system)
        layout.addWidget(btn_reboot)

        layout.addStretch()
        return page

    # --- Actions ---

    def set_package_preset(self, preset):
        for pkg, item in self.pkg_items_map.items():
            if preset == "minimal":
                item.setCheckState(0, QtCore.Qt.CheckState.Unchecked)
            elif preset == "all":
                item.setCheckState(0, QtCore.Qt.CheckState.Checked)
            elif preset == "recommended":
                parent_text = item.parent().text(0)
                is_rec = not ("DoD CAC" in parent_text or "System Maintenance" in parent_text)
                item.setCheckState(0, QtCore.Qt.CheckState.Checked if is_rec else QtCore.Qt.CheckState.Unchecked)

    def collect_user_selections(self):
        # 1. Profile
        self.is_vanilla = self.rb_profile_vanilla.isChecked()

        # 2. WM Choice
        if self.rb_umbriel.isChecked():
            self.selected_wm = "wm-umbriel"
        elif self.rb_hyprland.isChecked():
            self.selected_wm = "wm-hyprland"
        else:
            self.selected_wm = "wm-niri"

        # 3. DM Choice
        if self.rb_dm_noctalia.isChecked():
            self.selected_dm = "noctalia-greeter"
        elif self.rb_dm_sddm.isChecked():
            self.selected_dm = "sddm"
        else:
            self.selected_dm = "none"

        # 4. Packages
        self.selected_packages = set(self.pm.read_package_file("core.txt"))
        self.selected_packages.update(self.pm.read_package_file(f"{self.selected_wm}.txt"))
        self.selected_packages.update(self.dm.get_dm_packages(self.selected_dm))

        for pkg, item in self.pkg_items_map.items():
            if item.checkState(0) == QtCore.Qt.CheckState.Checked:
                self.selected_packages.add(pkg)

        # 5. Stow Modules
        self.selected_stow_modules = set()
        if not self.is_vanilla:
            if self.cb_stow_common.isChecked(): self.selected_stow_modules.add("common")
            if self.cb_stow_shell.isChecked(): self.selected_stow_modules.add("shell")
            if self.cb_stow_wm.isChecked(): self.selected_stow_modules.add(self.selected_wm)
            if self.cb_stow_noctalia.isChecked(): self.selected_stow_modules.add("noctalia")
            if self.cb_stow_bin.isChecked(): self.selected_stow_modules.add("bin")
            if self.cb_stow_wallpapers.isChecked(): self.selected_stow_modules.add("wallpapers")

        # 6. AUR helper
        self.aur_helper = "yay" if self.rb_yay.isChecked() else "paru"

    def update_summary_page(self):
        self.collect_user_selections()
        wm_names = {
            "wm-umbriel": "Umbriel Wayland Compositor",
            "wm-hyprland": "Hyprland",
            "wm-niri": "Niri"
        }
        dm_names = {
            "noctalia-greeter": "Noctalia Greeter (greetd + blur + avatar)",
            "sddm": "SDDM (Simple SDDM 2)",
            "none": "None (Console / TTY)"
        }
        self.lbl_summary_profile.setText(f"<b>Installation Profile:</b> {'Vanilla (Packages Only)' if self.is_vanilla else 'Full Custom Dotfiles & Themes'}")
        self.lbl_summary_wm.setText(f"<b>Window Manager:</b> {wm_names.get(self.selected_wm)}")
        self.lbl_summary_dm.setText(f"<b>Display Manager:</b> {dm_names.get(self.selected_dm)}")
        self.lbl_summary_pkgs.setText(f"<b>Total Packages to Install:</b> {len(self.selected_packages)}")
        stow_text = ", ".join(self.selected_stow_modules) if self.selected_stow_modules else "None (Vanilla Profile)"
        self.lbl_summary_stow.setText(f"<b>Stow Modules to Deploy:</b> {stow_text}")
        self.lbl_summary_aur.setText(f"<b>AUR Helper:</b> {self.aur_helper}")

    def update_nav_buttons(self):
        idx = self.stack.currentIndex()
        self.step_list.setCurrentRow(idx)

        self.btn_back.setEnabled(idx > 0 and idx < 6)
        self.btn_next.setEnabled(idx < 7)

        if idx == 5:
            self.btn_next.setText("Install Now 🚀")
        elif idx == 6:
            self.btn_back.setEnabled(False)
            self.btn_next.setEnabled(False)
            self.btn_next.setText("Installing...")
        elif idx == 7:
            self.btn_back.setEnabled(False)
            self.btn_next.setText("Finished ✓")
            self.btn_next.setEnabled(False)
        else:
            self.btn_next.setText("Next →")

    def go_next(self):
        idx = self.stack.currentIndex()
        if idx == 4:
            self.update_summary_page()
        if idx == 5:
            self.stack.setCurrentIndex(6)
            self.update_nav_buttons()
            self.start_installation()
            return

        if idx < self.stack.count() - 1:
            self.stack.setCurrentIndex(idx + 1)
            self.update_nav_buttons()

    def go_back(self):
        idx = self.stack.currentIndex()
        if idx > 0:
            self.stack.setCurrentIndex(idx - 1)
            self.update_nav_buttons()

    def append_log(self, text):
        QtCore.QMetaObject.invokeMethod(self.log_text, "append", QtCore.Qt.ConnectionType.QueuedConnection, QtCore.Q_ARG(str, text))

    def set_progress(self, val, msg=""):
        QtCore.QMetaObject.invokeMethod(self.progress_bar, "setValue", QtCore.Qt.ConnectionType.QueuedConnection, QtCore.Q_ARG(int, val))
        if msg:
            QtCore.QMetaObject.invokeMethod(self.lbl_status, "setText", QtCore.Qt.ConnectionType.QueuedConnection, QtCore.Q_ARG(str, msg))

    def start_installation(self):
        t = threading.Thread(target=self.run_install_thread)
        t.daemon = True
        t.start()

    def run_install_thread(self):
        try:
            self.append_log("--- Installation Started ---")
            self.set_progress(5, "Optimizing pacman configuration...")

            # 1. Enable parallel downloads
            self.pm.enable_parallel_downloads(self.append_log)
            self.set_progress(15, "Resolving package requirements...")

            # Separate pacman vs aur packages accurately
            pacman_pkgs, aur_pkgs = self.pm.split_packages(self.selected_packages)

            # 2. Install pacman packages
            self.set_progress(25, f"Installing {len(pacman_pkgs)} pacman packages...")
            self.pm.install_pacman_packages(pacman_pkgs, self.append_log)

            # 3. Install AUR helper & AUR packages
            if aur_pkgs:
                self.set_progress(45, f"Setting up AUR helper ({self.aur_helper})...")
                helper = self.pm.install_aur_helper(self.aur_helper, self.append_log)
                if helper:
                    self.set_progress(55, f"Installing {len(aur_pkgs)} AUR packages...")
                    self.pm.install_aur_packages(aur_pkgs, helper, self.append_log)

            # 4. Verify & Ensure Window Manager is built and installed (fallback to source build)
            self.set_progress(68, f"Verifying {self.selected_wm} installation...")
            self.pm.ensure_wm_installed(self.selected_wm, self.append_log)

            # 5. Deploy Dotfiles (Only if Full profile)
            if not self.is_vanilla:
                self.set_progress(78, "Deploying dotfiles with GNU Stow...")
                for mod in self.selected_stow_modules:
                    self.sm.stow_package(mod, self.append_log)

                self.sm.replace_home_placeholders(self.append_log)
            else:
                self.append_log("[*] Vanilla Profile selected: Skipping dotfile deployment.")

            # 6. Display Manager Setup
            if self.selected_dm != "none":
                self.set_progress(88, f"Configuring {self.selected_dm} display manager...")
                self.dm.setup_display_manager(self.selected_dm, self.selected_wm, self.append_log)

            # 7. Check CAC setup if selected
            if any("ccid" in p for p in self.selected_packages):
                self.set_progress(95, "Configuring DoD CAC certificates...")
                setup_cac(self.append_log)


            self.set_progress(100, "Installation completed!")
            self.append_log("--- All tasks finished successfully! ---")

            time.sleep(1)
            QtCore.QMetaObject.invokeMethod(self.stack, "setCurrentIndex", QtCore.Qt.ConnectionType.QueuedConnection, QtCore.Q_ARG(int, 7))
            QtCore.QMetaObject.invokeMethod(self, "update_nav_buttons", QtCore.Qt.ConnectionType.QueuedConnection)

        except Exception as e:
            self.append_log(f"[ERROR] Exception during installation: {e}")

    def reboot_system(self):
        import subprocess
        subprocess.run(["sudo", "systemctl", "reboot"])

def main():
    app = QtWidgets.QApplication(sys.argv)
    window = InstallerWindow()
    window.show()
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
