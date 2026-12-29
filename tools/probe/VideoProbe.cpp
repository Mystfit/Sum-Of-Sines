// A plugin for Exodus that lets a script watch a ROM run: it saves chosen frames and records the sound chips.
//
// It is loaded from a private Exodus home folder (see tools/exodus.py), so nothing in Exodus itself is changed.
// Environment:  PROBE_OUT   folder for the results
//               PROBE_FRAMES  "from-to/step,..." in frames since the start
//               PROBE_STOP  the frame at which the emulator quits
//               PROBE_WAV   1: record YM2612 and PSG, 2: also every FM channel by itself
//               PROBE_RAM   1: also save work RAM with every frame
#include "Extension/Extension.pkg"
#include "315-5313/IS315_5313.h"
#include "YM2612/IYM2612.h"
#include "SN76489/ISN76489.h"
#include "Memory/IMemory.h"
#include <atomic>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <string>
#include <thread>
#include <unistd.h>
#include <vector>

struct Range { unsigned from, to, step; };
static std::string Env(const char* n, const char* d = "") { const char* v = getenv(n); return v ? v : d; }
static std::wstring Wide(const std::string& s) { return std::wstring(s.begin(), s.end()); }

class VideoProbe : public Extension
{
public:
	VideoProbe(const std::wstring& c, const std::wstring& i, unsigned int m) : Extension(c, i, m) {}
	virtual bool BuildExtension() { if (!Env("PROBE_OUT").empty()) std::thread([this] { Watch(); }).detach(); return true; }

private:
	void Watch()
	{
		const std::string out = Env("PROBE_OUT");
		std::vector<Range> ranges;
		std::string spec = Env("PROBE_FRAMES");
		for (size_t p = 0; p < spec.size();)
		{
			size_t e = spec.find(',', p); if (e == std::string::npos) e = spec.size();
			unsigned a = 0, b = 0, s = 1; int n = sscanf(spec.substr(p, e - p).c_str(), "%u-%u/%u", &a, &b, &s);
			if (n == 1) b = a;
			if (n >= 1) ranges.push_back({ a, b, s ? s : 1 });
			p = e + 1;
		}
		const unsigned stop = (unsigned) atoi(Env("PROBE_STOP", "600").c_str());
		const int wav = atoi(Env("PROBE_WAV", "0").c_str());

		IS315_5313* vdp = nullptr; IYM2612* ym = nullptr; ISN76489* psg = nullptr; IMemory *ram = nullptr, *zram = nullptr;
		for (int tries = 0; tries < 600; ++tries)
		{
			std::this_thread::sleep_for(std::chrono::milliseconds(50));
			std::list<IDevice*> devices = GetSystemInterface().GetLoadedDevices();
			bool rom = false;
			for (IDevice* d : devices)
			{
				std::wstring name = d->GetDeviceInstanceName();
				if (auto* v = dynamic_cast<IS315_5313*>(d)) vdp = v;
				if (auto* y = dynamic_cast<IYM2612*>(d)) ym = y;
				if (auto* s = dynamic_cast<ISN76489*>(d)) psg = s;
				if (name == L"RAM") ram = dynamic_cast<IMemory*>(d);
				if (name == L"Z80 RAM") zram = dynamic_cast<IMemory*>(d);
				if (name == L"ROM") rom = true;
			}
			if (vdp && ym && psg && rom) break;
		}
		if (!vdp || !ym || !psg) { fprintf(stderr, "probe: devices not found\n"); _exit(2); }
		std::this_thread::sleep_for(std::chrono::milliseconds(400));
		if (wav)
		{
			ym->SetAudioLoggingOutputPath(Wide(out + "/ym.wav")); ym->SetAudioLoggingEnabled(true);
			psg->SetAudioLoggingOutputPath(Wide(out + "/psg.wav")); psg->SetAudioLoggingEnabled(true);
			if (wav > 1) for (unsigned c = 0; c < 6; ++c)
			{
				ym->SetChannelAudioLoggingOutputPath(c, Wide(out + "/ym" + std::to_string(c + 1) + ".wav")); ym->SetChannelAudioLoggingEnabled(c, true);
			}
		}
		const unsigned first = vdp->GetImageLastRenderedFrameToken();
		const auto began = std::chrono::steady_clock::now();
		GetSystemInterface().RunSystem();
		unsigned last = first, missed = 0;
		for (;;)
		{
			const unsigned now = vdp->GetImageLastRenderedFrameToken();
			if (now == last) { std::this_thread::sleep_for(std::chrono::microseconds(300)); continue; }
			if (now != last + 1) missed += now - last - 1;
			last = now;
			const unsigned frame = now - first;
			for (const Range& r : ranges) if (frame >= r.from && frame <= r.to && (frame - r.from) % r.step == 0) { Save(vdp, ram, out, frame); break; }
			if (frame >= stop) break;
		}
		GetSystemInterface().StopSystem();
		if (zram) if (FILE* f = fopen((out + "/z80.bin").c_str(), "wb")) { for (unsigned a = 0; a < 0x2000; ++a) fputc(zram->ReadMemoryEntry(a), f); fclose(f); }
		if (wav) { ym->SetAudioLoggingEnabled(false); psg->SetAudioLoggingEnabled(false); if (wav > 1) for (unsigned c = 0; c < 6; ++c) ym->SetChannelAudioLoggingEnabled(c, false); }
		const double s = std::chrono::duration<double>(std::chrono::steady_clock::now() - began).count();
		fprintf(stderr, "probe: %u frames in %.1f s (%.0f%% of real speed), %u not seen\n", last - first, s, 100 * (last - first) / 59.92 / s, missed);
		fflush(nullptr);
		_exit(0);
	}

	void Save(IS315_5313* vdp, IMemory* ram, const std::string& out, unsigned frame)
	{
		const unsigned plane = vdp->GetImageCompletedBufferPlaneNo();
		vdp->LockImageBufferData(plane);
		unsigned x0, x1, y0, y1;
		vdp->GetImageBufferActiveScanPosY(plane, y0, y1);
		const unsigned char* data = vdp->GetImageBufferData(plane);
		vdp->GetImageBufferActiveScanPosX(plane, y0, x0, x1);
		std::vector<unsigned char> rgb; rgb.reserve(320 * 240 * 3);
		for (unsigned y = y0; y < y1; ++y) for (unsigned x = x0; x < x1; ++x)
		{
			const unsigned char* p = data + (y * IS315_5313::ImageBufferWidth + x) * 4;
			rgb.push_back(p[0]); rgb.push_back(p[1]); rgb.push_back(p[2]);
		}
		vdp->UnlockImageBufferData(plane);
		char name[64]; snprintf(name, sizeof name, "/f%06u.ppm", frame);
		if (FILE* f = fopen((out + name).c_str(), "wb")) { fprintf(f, "P6\n%u %u\n255\n", x1 - x0, y1 - y0); fwrite(rgb.data(), 1, rgb.size(), f); fclose(f); }
		if (ram && Env("PROBE_RAM") == "1")
		{
			snprintf(name, sizeof name, "/r%06u.bin", frame);
			if (FILE* f = fopen((out + name).c_str(), "wb")) { for (unsigned a = 0; a < 0x8000; ++a) { unsigned v = ram->ReadMemoryEntry(a); fputc(v >> 8, f); fputc(v, f); } fclose(f); }
		}
	}
};

static IExtension* Make(const wchar_t* c, const wchar_t* i, unsigned int m) { return static_cast<IExtension*>(new VideoProbe(c, i, m)); }
static void Drop(IExtension* e) { delete static_cast<VideoProbe*>(e); }
extern "C" __declspec(dllexport) unsigned int GetInterfaceVersion() { return EXODUS_INTERFACEVERSION; }
extern "C" __declspec(dllexport) bool GetExtensionEntry(unsigned int n, IExtensionInfo& entry)
{
	if (n) return false;
	entry.SetExtensionSettings(Make, Drop, L"VideoProbe", L"VideoProbe", 1, L"", L"", true);
	return true;
}
