"""Compile the production mode handlers with host-side boundary fakes.

This exercises state transitions and FTS mask/error handling without an Android
build tree; generated Binder interfaces and hardware remain build/device checks.
"""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

DEVICE = Path(__file__).absolute().parents[1]


def function(source, signature):
    start = source.index(signature)
    opening = source.index("{", start)
    depth = 1
    end = opening + 1
    while depth:
        depth += (source[end] == "{") - (source[end] == "}")
        end += 1
    return source[start:end]


def compile_and_run(code, language):
    compiler = shutil.which("c++" if language == "c++" else "cc")
    if compiler is None:
        raise unittest.SkipTest("Host compiler unavailable")
    with tempfile.TemporaryDirectory(prefix="crux-power-test-") as temporary:
        source = Path(temporary) / ("test.cpp" if language == "c++" else "test.c")
        executable = Path(temporary) / "test"
        source.write_text(code)
        subprocess.run([compiler, "-std=c++17" if language == "c++" else "-std=gnu11",
                        str(source), "-o", str(executable)], check=True)
        subprocess.run([str(executable)], check=True)


class PowerModeTest(unittest.TestCase):
    def test_sustained_performance_and_double_tap_errors(self):
        source = (DEVICE / "power-libperfmgr/aidl/Power.cpp").read_text()
        handlers = function(source, "ndk::ScopedAStatus Power::setMode(")
        handlers += function(source, "ndk::ScopedAStatus Power::setBoost(")
        compile_and_run(r"""
#include <cassert>
#include <chrono>
#include <memory>
#include <sstream>
#include <string>
#include <vector>
#define LOG(x) std::ostringstream()
#define PLOG(x) std::ostringstream()
#define ATRACE_INT(a,b) ((void)0)
#define EX_ILLEGAL_STATE 5
#define TARGET_TAP_TO_WAKE_NODE "touch-node"
namespace ndk {
struct ScopedAStatus {
 int error;
 static ScopedAStatus ok() { return {0}; }
 static ScopedAStatus fromExceptionCode(int error) { return {error}; }
};
}
enum class Mode {DOUBLE_TAP_TO_WAKE, LOW_POWER, SUSTAINED_PERFORMANCE, LAUNCH,
 FIXED_PERFORMANCE, EXPENSIVE_RENDERING, INTERACTIVE, DEVICE_IDLE,
 DISPLAY_INACTIVE, AUDIO_STREAMING_LOW_LATENCY};
enum class Boost {INTERACTION, DISPLAY_UPDATE_IMMINENT, ML_ACC, AUDIO_LAUNCH};
std::string toString(Mode mode) {
 return mode == Mode::SUSTAINED_PERFORMANCE ? "SUSTAINED_PERFORMANCE" : "mode";
}
std::string toString(Boost) { return "boost"; }
namespace android::base {
static bool writeOk = true;
static std::string lastValue;
bool WriteStringToFile(const std::string &value, const char *, bool) {
 lastValue = value; return writeOk;
}
}
struct HintManager {
 std::vector<std::string> started, ended;
 void DoHint(const std::string &hint) { started.push_back(hint); }
 void DoHint(const std::string &hint, std::chrono::milliseconds) { DoHint(hint); }
 void EndHint(const std::string &hint) { ended.push_back(hint); }
};
struct InteractionHandler { int count = 0; void Acquire(int) { ++count; } };
struct PowerSessionManager {
 static PowerSessionManager *getInstance() { static PowerSessionManager p; return &p; }
 void updateHintMode(const std::string &, bool) {}
};
struct Power {
 std::shared_ptr<HintManager> mHintManager = std::make_shared<HintManager>();
 std::shared_ptr<InteractionHandler> mInteractionHandler = std::make_shared<InteractionHandler>();
 bool mSustainedPerfModeOn = false;
 ndk::ScopedAStatus setMode(Mode, bool);
 ndk::ScopedAStatus setBoost(Boost, int32_t);
};
""" + handlers + r"""
int main() {
 Power p;
 assert(p.setMode(Mode::SUSTAINED_PERFORMANCE, true).error == 0);
 assert(p.mSustainedPerfModeOn);
 assert(p.mHintManager->started.back() == "SUSTAINED_PERFORMANCE");
 p.setBoost(Boost::INTERACTION, 100);
 p.setMode(Mode::LAUNCH, true);
 assert(p.mInteractionHandler->count == 0);
 assert(p.mHintManager->started.size() == 1);
 assert(p.setMode(Mode::SUSTAINED_PERFORMANCE, false).error == 0);
 assert(!p.mSustainedPerfModeOn);
 assert(p.mHintManager->ended.back() == "SUSTAINED_PERFORMANCE");
 p.setBoost(Boost::INTERACTION, 100);
 p.setMode(Mode::LAUNCH, true);
 assert(p.mInteractionHandler->count == 1);
 assert(p.mHintManager->started.size() == 2);
 assert(p.setMode(Mode::DOUBLE_TAP_TO_WAKE, true).error == 0);
 assert(android::base::lastValue == "1");
 assert(p.setMode(Mode::DOUBLE_TAP_TO_WAKE, false).error == 0);
 assert(android::base::lastValue == "0");
 android::base::writeOk = false;
 assert(p.setMode(Mode::DOUBLE_TAP_TO_WAKE, true).error == EX_ILLEGAL_STATE);
}
""", "c++")


if __name__ == "__main__":
    unittest.main()
