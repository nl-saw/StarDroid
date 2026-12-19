#!/usr/bin/env python3
"""Exercise the double-tap window defaults and settings migration."""
from pathlib import Path
import json, subprocess

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'app/src/main/java/org/openbw/androidtest'
OUT = ROOT / 'build-native/doubletap'


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    controls = (SRC / 'ControlSettings.java').read_text()
    surface = (SRC / 'NativeSurface.java').read_text()
    stub = OUT / 'stub/android/content/SharedPreferences.java'
    stub.parent.mkdir(parents=True, exist_ok=True)
    stub.write_text('''package android.content;
public interface SharedPreferences {
  String getString(String key, String fallback);
  Editor edit();
  interface Editor { Editor putString(String key, String value); void apply(); }
}
''')
    source = OUT / 'DoubleTapSettingsTest.java'
    source.write_text((ROOT / 'tests/DoubleTapSettingsTest.java.in').read_text())
    classes = OUT / 'classes'
    classes.mkdir(exist_ok=True)
    java = ROOT / '.tools/jdk-17.0.21+9/bin'
    json_jar = ROOT / 'build-native/json-20240303.jar'
    compiled = subprocess.run([str(java / 'javac'), '--release', '8', '-encoding', 'UTF-8',
                               '-cp', str(json_jar), '-d', str(classes),
                               str(SRC / 'ControlSettings.java'), str(stub), str(source)],
                              capture_output=True, text=True)
    (OUT / 'compile.log').write_text(compiled.stdout + compiled.stderr)
    compiled.check_returncode()
    result = subprocess.run([str(java / 'java'), '-cp',
                             str(classes) + ':' + str(json_jar),
                             'org.openbw.androidtest.DoubleTapSettingsTest'],
                            capture_output=True, text=True)
    (OUT / 'test.log').write_text(result.stdout + result.stderr)
    if result.returncode:
        print(result.stdout + result.stderr)
    result.check_returncode()
    parsed = json.loads(next(line[7:] for line in result.stdout.splitlines() if line.startswith('RESULT ')))
    routing = {
        'defaultIs500ms': 'doubleTapMs = 500' in controls,
        'maximumIs800ms': 'clamp(j.optInt("doubleTapMs", doubleTapMs), 180, 800)' in controls,
        'oldDefaultMigrated': 'version < 3 && doubleTapMs == 300' in controls,
        'windowCyclesTo800': 'controls.doubleTapMs >= 800 ? 200' in surface,
        'pressTimeMeasured': 'downAt - lastTapAt < controls.doubleTapMs' in surface,
        'oldReleaseTimeGone': 'time - lastTapAt < controls.doubleTapMs' not in surface,
    }
    assert all(routing.values()), routing
    print(json.dumps({'passed': True, 'result': parsed, 'routing': routing}))


if __name__ == '__main__':
    main()
