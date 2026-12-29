# What it takes to build Sum of Sines, for Homebrew on a Mac or on Linux:    brew bundle
brew "m68k-elf-binutils"
brew "m68k-elf-gcc"
brew "cmake"
brew "python"

# SGDK's resource compiler is a Java program (version 8 or later). Temurin comes ready-made for every Mac; Homebrew's own openjdk
# would be compiled for hours on the older ones. If JAVA_HOME already names a Java, Temurin isn't needed:
#   HOMEBREW_BUNDLE_CASK_SKIP=temurin brew bundle
if OS.mac?
  cask "temurin" unless system("/usr/libexec/java_home", out: File::NULL, err: File::NULL)
else
  brew "openjdk"
end
