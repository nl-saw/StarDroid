#!/usr/bin/env python3
"""Exercise the production hold-to-deselect timer through a host shim."""
from pathlib import Path
import json, subprocess
from run_lobby_ui94 import method

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'app/src/main/java/org/openbw/androidtest'
OUT = ROOT / 'build-native/hold-deselect'


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    surface = (SRC / 'NativeSurface.java').read_text()
    controls = (SRC / 'ControlSettings.java').read_text()
    runtime = (ROOT / 'native/runtime.cpp').read_text()
    harness = (ROOT / 'tests/HoldDeselectTest.java.in').read_text()
    harness = harness.replace('/* METHOD */', method(surface, 'updateHoldDeselect'))
    source = OUT / 'HoldDeselectTest.java'
    source.write_text(harness)
    java = ROOT / '.tools/jdk-17.0.21+9/bin'
    classes = OUT / 'classes'
    classes.mkdir(exist_ok=True)
    compiled = subprocess.run([str(java / 'javac'), '--release', '8', '-encoding', 'UTF-8',
                               '-d', str(classes), str(source)], capture_output=True, text=True)
    (OUT / 'compile.log').write_text(compiled.stdout + compiled.stderr)
    compiled.check_returncode()
    result = subprocess.run([str(java / 'java'), '-cp', str(classes),
                             'org.openbw.androidtest.HoldDeselectTest'],
                            capture_output=True, text=True)
    (OUT / 'test.log').write_text(result.stdout + result.stderr)
    if result.returncode:
        print(result.stdout + result.stderr)
    result.check_returncode()
    parsed = json.loads(next(line[7:] for line in result.stdout.splitlines() if line.startswith('RESULT ')))
    routing = {
        'timerRunsInTick': 'syncAudio();\n    updateHoldDeselect();' in surface,
        'thresholdIs500ms': 'HOLD_DESELECT_MS = 500' in surface,
        'jitterTolerance': 'HOLD_DESELECT_SLOP = 24' in surface,
        'jitterKeepsHold': 'gesture.equals("pan") || gesture.equals("box")' in surface,
        'releaseFallback': 'boolean holdClear = smallHold && !targeting && time - downAt >= HOLD_DESELECT_MS' in surface,
        'boxHoldCancelsDrag': 'if (mode.equals("box")) NativeBridge.command(5, 0, 0, 0, 0);' in surface,
        'tapOrDeselectCanDrag': surface.count('(gesture.equals("tap") || gesture.equals("deselect"))') >= 2,
        'pinchStartsWithDeselect': 'Arrays.asList("tap", "pan", "box", "place", "aim", "pinch", "deselect").contains(gesture)' in surface,
        'deselectReleasesOneShot': 'if (mode.equals("box") || mode.equals("tap") || mode.equals("deselect")) oneShotSelect = false;' in surface,
        'hudBlocksDeselectHold': 'gesture.equals("tap") || gesture.equals("deselect") || gesture.equals("box")' in surface,
        'nativeClearCommand': 'if(op==56){if(g_ui){g_ui->current_selection_clear();g_ui->on_selection(false);}return;}' in runtime,
        'noTimeBasedDrag': 'return dragMode == 1 ? "box" : "pan";' in controls,
        'noHoldSelectFlag': 'oneShotSelect ? 1 : 0' in surface,
        'noSelectionHoldUi': '"Selection hold"' not in surface and '"Hold tap always selects"' not in surface,
        'noLegacyHoldFields': 'holdMs' not in controls and 'holdSelect' not in controls,
    }
    assert all(routing.values()), routing
    print(json.dumps({'passed': True, 'result': parsed, 'routing': routing}))


if __name__ == '__main__':
    main()
