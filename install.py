#!/usr/bin/env python3
"""
Installation script for Quietfeed.
Run once: python install.py
"""

import os
import sys
import subprocess

# Required packages
REQUIRED_PACKAGES = ["flask>=3.0", "feedparser>=6.0", "bleach>=6.0"]

def get_app_path():
    return os.path.dirname(os.path.abspath(__file__))

def install_requirements():
    """Install required packages."""
    print("📦 Installing requirements...")
    subprocess.check_call([sys.executable, "-m", "pip", "install", "--quiet"] + REQUIRED_PACKAGES)
    print("✅ Requirements installed.")

# def create_shortcut_windows(app_path):
#     """Create shortcut in application folder."""
#     python_exe = sys.executable
#     app_script = os.path.join(app_path, "app.py")
#     shortcut_path = os.path.join(app_path, "Quietfeed.lnk")
    
#     # PowerShell to create shortcut
#     ps_command = f'''
# $ws = New-Object -ComObject WScript.Shell
# $s = $ws.CreateShortcut("{shortcut_path}")
# $s.TargetPath = "{python_exe}"
# $s.Arguments = '"{app_script}"'
# $s.WorkingDirectory = "{app_path}"
# $s.Save()
# '''
#     result = subprocess.run(["powershell", "-Command", ps_command], capture_output=True, text=True)
#     if result.returncode == 0 and os.path.exists(shortcut_path):
#         return shortcut_path
#     return None


def get_icon_path():
    """Get the path to the application icon."""
    app_path = get_app_path()
    icon_path = os.path.join(app_path, "static", "bibpromp.ico")
    
    # If .ico doesn't exist, try .png or other common formats
    if not os.path.exists(icon_path):
        for ext in ['.png', '.svg', '.icns']:
            alt_icon = os.path.join(app_path, "static", f"bibpromp{ext}")
            if os.path.exists(alt_icon):
                return alt_icon
    
    return icon_path if os.path.exists(icon_path) else None

def create_simple_shortcut_windows(app_path):
    """Fallback method to create a .bat file if pywin32 fails."""
    shortcut_path = os.path.join(app_path, "Quietfeed.bat")
    python_exe = sys.executable
    app_script = os.path.join(app_path, "app.py")
    
    with open(shortcut_path, 'w') as f:
        f.write('@echo off\n')
        f.write(f'cd /d "{app_path}"\n')
        f.write(f'"{python_exe}" "{app_script}"\n')
        f.write('pause\n')
    
    print(f"✅ Batch file created: {shortcut_path}")
    print("   Note: For a proper shortcut with icon, please run: pip install pywin32")
    return shortcut_path

def create_shortcut_windows(app_path):
    """Create a proper .lnk shortcut for Windows with icon."""
    try:
        import win32com.client
    except ImportError:
        print("⚠️ pywin32 not installed. Installing it for better shortcut support...")
        try:
            subprocess.check_call([sys.executable, "-m", "pip", "install", "pywin32"])
            import win32com.client
        except:
            print("❌ Could not install pywin32. Shortcut will be created without icon.")
            return create_simple_shortcut_windows(app_path)
    
    python_exe = sys.executable
    app_script = os.path.join(app_path, "app.py")
    shortcut_path = os.path.join(app_path, "Quietfeed.lnk")
    
    # Get icon path
    icon_path = get_icon_path()
    
    # Create the shortcut
    shell = win32com.client.Dispatch("WScript.Shell")
    shortcut = shell.CreateShortCut(shortcut_path)
    
    # Set to open with cmd.exe and run the Python script
    shortcut.TargetPath = "cmd.exe"
    shortcut.Arguments = f'/k "cd /d "{app_path}" && "{python_exe}" "{app_script}"'
    shortcut.WorkingDirectory = app_path
    shortcut.Description = "Dyslexic friendly RSS reader"
    
    # Set icon if available
    if icon_path and os.path.exists(icon_path):
        shortcut.IconLocation = icon_path
    else:
        shortcut.IconLocation = python_exe + ",0"  # Fallback to Python icon
    
    shortcut.Save()
    print(f"✅ Shortcut created: {shortcut_path}")
    if icon_path:
        print(f"   Icon applied: {icon_path}")
    return shortcut_path

def main():
    print("=" * 40)
    print("Quietfeed Installation")
    print("=" * 40)
    
    install_requirements()
    
    app_path = get_app_path()
       
    shortcut = create_shortcut_windows(app_path)

    if shortcut and os.path.exists(shortcut):
        print(f"\n✅ Installation complete!")
        print(f"📁 Shortcut created: {os.path.basename(shortcut)}")
        print(f"📌 Double-click '{os.path.basename(shortcut)}' to run Quietfeed")
    else:
        print(f"\n⚠️ Could not create shortcut. Run manually: python app.py")


    print("=" * 40)

if __name__ == "__main__":
    main()