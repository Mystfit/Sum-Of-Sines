"""Runs a ROM in Exodus without touching it by hand: saves frames as PNG and records the sound.

    exodus.py ROM OUT --frames 0-600/30 --stop 600 [--wav 1|2] [--ram] [--pal] [--sheet]

It uses the Exodus that was built in ../Exodus/build-macos, with a home folder of its own (build/exodus-home) and one extra
plugin (tools/probe/VideoProbe.cpp). The user's Exodus settings are not touched.
"""
import argparse, os, shutil, subprocess, sys
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parent.parent
EXODUS = Path(os.environ.get("EXODUS_SOURCE", ROOT.parent / "Exodus"))
B = EXODUS / "build-macos"; APP = B / "Exodus.app/Contents"
HOME = ROOT / "build/exodus-home"

def plugin():
    src, out = ROOT / "tools/probe/VideoProbe.cpp", ROOT / "build/VideoProbe.dylib"
    if out.exists() and out.stat().st_mtime > src.stat().st_mtime: return out
    out.parent.mkdir(exist_ok=True)
    libs = "Extension SystemInterface Processor GenericAccess Device WindowsControls HierarchicalStorage Image ZIP ThreadLib Debug Stream ExtensionInterface DeviceInterface Stream WindowsSupport".split()
    subprocess.run(["c++", "-std=c++17", "-O2", "-arch", "arm64", "-mmacosx-version-min=11.0", "-fms-extensions", "-w", "-DEX_DLLINTERFACE", "-DUNICODE", "-D_UNICODE", "-D_STATICLIB",
        f"-I{EXODUS}/Support Libraries", f"-I{EXODUS}/ExodusSDK", f"-I{EXODUS}/Devices", f"-I{EXODUS}/Platform/MacOS/Win32Compat/include",
        "-bundle", "-Xlinker", "-exported_symbols_list", "-Xlinker", f"{EXODUS}/Platform/MacOS/PluginExports.txt", str(src), "-o", str(out),
        *[f"{B}/lib{l}.a" for l in libs], "-L/opt/homebrew/lib", "-ljpeg", "-lpng", "-ltiff", "-lz", "-lexpat", f"{APP}/Frameworks/libWin32Compat.dylib",
        f"-Wl,-rpath,{APP}/Frameworks"], check=True)
    subprocess.run(["codesign", "--force", "--sign", "-", str(out)], check=True, capture_output=True)
    return out

def home(rom, pal, throttle):
    p = plugin()
    a = HOME / "Assemblies"; shutil.rmtree(HOME, ignore_errors=True); a.mkdir(parents=True)
    for f in (APP / "PlugIns").iterdir(): (a / f.name).symlink_to(f)
    shutil.copy(p, a / "VideoProbe.dylib")
    shutil.copytree(EXODUS / "Data", HOME / "Data"); m = HOME / "Data/Modules"
    (m / "rom.xml").write_text(f'''<Module SystemClassName="SegaMegaDrive" ModuleClassName="Probe" ModuleInstanceName="Probe" ProgramModule="1">
<System.ImportConnector ConnectorClassName="CartridgePort" ConnectorInstanceName="Cartridge Port" />
<System.ImportBusInterface ConnectorInstanceName="Cartridge Port" BusInterfaceName="BusInterface" ImportName="BusInterface" />
<System.ImportSystemLine ConnectorInstanceName="Cartridge Port" SystemLineName="CART" ImportName="CART" />
<Device DeviceName="ROM16" InstanceName="ROM" BinaryDataPresent="1" SeparateBinaryData="1">{escape(str(rom))}</Device>
<BusInterface.MapDevice BusInterfaceName="BusInterface" DeviceInstanceName="ROM" CELineConditions="FCCPUSpace=0, CE0=1" MemoryMapBase="000000" MemoryMapSize="400000" AddressMask="7FFFFF" AddressDiscardLowerBitCount="1" />
<System.SetLineState SystemLineName="CART" Value="1" /></Module>''')
    s = (m / "MegaDriveTestSystemNoBios.xml").read_text("utf-8-sig")
    s = s.replace("	</ModuleRelationships>", '''		<Module ModuleID="3" SystemClassName="SegaMegaDrive" ModuleClassName="Probe" ModuleInstanceName="Probe" FilePath="rom.xml">
			<ImportConnector ExportingModuleID="0" ConnectorClassName="CartridgePort" ConnectorInstanceNameLocal="Cartridge Port" ConnectorInstanceNameRemote="Cartridge Port" />
		</Module>
	</ModuleRelationships>''')
    if pal: s = s.replace('SettingName="Region" OptionName="U"', 'SettingName="Region" OptionName="E"')
    (m / "probe.xml").write_text(s, "utf-8-sig")
    x = (EXODUS / "settings.xml").read_text("utf-8-sig").replace("MegaDriveTestSystemNoBios.xml", "probe.xml").replace("<EnableThrottling>1", f"<EnableThrottling>{int(throttle)}")
    x = x.replace("<RunWhenProgramModuleLoaded>1", "<RunWhenProgramModuleLoaded>0").replace("<EnablePersistentState>1", "<EnablePersistentState>0")
    (HOME / "settings.xml").write_text(x, "utf-8-sig")

def run(rom, out, frames="", stop=600, wav=0, ram=False, pal=False, throttle=False, timeout=3000):
    out = Path(out).resolve(); out.mkdir(parents=True, exist_ok=True)
    for f in [*out.glob("f*.p?m"), *out.glob("f*.png"), *out.glob("r*.bin")]: f.unlink()
    home(Path(rom).resolve(), pal, throttle)
    env = {**os.environ, "EXODUS_HOME": str(HOME), "PROBE_OUT": str(out), "PROBE_FRAMES": frames, "PROBE_STOP": str(stop), "PROBE_WAV": str(wav), "PROBE_RAM": "1" if ram else "0"}
    r = subprocess.run([str(APP / "MacOS/Exodus")], env=env, timeout=timeout, capture_output=True, text=True)
    print("\n".join(l for l in (r.stdout + r.stderr).splitlines() if "probe" in l) or (r.stdout + r.stderr)[-2000:])
    if r.returncode: print("exit code", r.returncode)
    from PIL import Image
    pics = []
    for f in sorted(out.glob("f*.ppm")):
        im = Image.open(f); im.load(); im.save(f.with_suffix(".png")); f.unlink(); pics.append((f.stem, im))
    return pics

def sheet(pics, path, columns=4, scale=1.0):
    from PIL import Image, ImageDraw
    if not pics: return
    w, h = int(pics[0][1].width * scale), int(pics[0][1].height * scale); rows = -(-len(pics) // columns)
    s = Image.new("RGB", (columns * (w + 4), rows * (h + 14)), (60, 60, 60)); d = ImageDraw.Draw(s)
    for i, (n, im) in enumerate(pics):
        x, y = i % columns * (w + 4), i // columns * (h + 14)
        s.paste(im.resize((w, h), Image.LANCZOS if scale < 1 else Image.NEAREST), (x, y + 12)); d.text((x + 2, y), n, fill=(255, 255, 255))
    s.save(path)

if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("rom"); a.add_argument("out"); a.add_argument("--frames", default=""); a.add_argument("--stop", type=int, default=600)
    a.add_argument("--wav", type=int, default=0); a.add_argument("--ram", action="store_true"); a.add_argument("--pal", action="store_true"); a.add_argument("--throttle", action="store_true")
    a.add_argument("--columns", type=int, default=4); a.add_argument("--scale", type=float, default=1.0)
    o = a.parse_args(); pics = run(o.rom, o.out, o.frames, o.stop, o.wav, o.ram, o.pal, o.throttle)
    sheet(pics, Path(o.out) / "sheet.png", o.columns, o.scale)
