"""
Quick smoke test — verifies all modules import correctly
without needing a running Qt application.
"""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))

errors = []

def try_import(mod):
    try:
        __import__(mod)
        print(f"  OK  {mod}")
    except Exception as e:
        print(f"  FAIL {mod}: {e}")
        errors.append(mod)

print("Checking imports...")
try_import("app.models")
try_import("app.database")
try_import("app.api")
try_import("app.worker")
try_import("app.gui.styles")

if errors:
    print(f"\nFailed: {errors}")
    sys.exit(1)
else:
    print("\nAll imports OK!")
    sys.exit(0)
