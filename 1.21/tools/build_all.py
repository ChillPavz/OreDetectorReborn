"""Build both 1.21.x bands and run each band's audits. Run from 1.21/ with JAVA_HOME at JDK 24.

    python tools/build_all.py [--skip-build]

Prints one line per build and per audit, then a verdict.
"""
import glob
import os
import subprocess
import sys

BANDS = ["1.21.1", "1.21.11"]
GRADLEW = os.path.abspath("gradlew.bat" if os.name == "nt" else "gradlew")


def main():
    if not os.path.isfile("settings.gradle"):
        sys.exit("run from the 1.21 folder")
    failed = []
    for band in BANDS:
        if "--skip-build" not in sys.argv:
            code = subprocess.run([GRADLEW, "build", "-Pmc=" + band, "--console=plain", "--no-daemon", "-q"],
                                  shell=(os.name == "nt")).returncode
            print("%s build: %s" % (band, "ok" if code == 0 else "FAILED (%d)" % code))
            if code:
                failed.append(band + " build")
                continue
        for tool in sorted(glob.glob(os.path.join("tools", band, "check_*.py"))) + ["tools/check_loot_injection.py", "tools/check_chamber_layer.py"]:
            result = subprocess.run([sys.executable, tool, "--mc", band], capture_output=True, text=True)
            last = (result.stdout.strip().splitlines() or ["(no output)"])[-1]
            print("%s %s: %s" % (band, os.path.basename(tool), last))
            if result.returncode:
                failed.append("%s %s" % (band, os.path.basename(tool)))
    print("\nALL PASSED" if not failed else "\nFAILED: " + ", ".join(failed))
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
