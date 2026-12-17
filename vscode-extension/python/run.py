import sys
from ar_lang.cli import main

try:
    code = main(sys.argv[1:])
    print(f"\n[انتهى التنفيذ برمز {code}]")
except KeyboardInterrupt:
    print("\n[تم الإيقاف]")
except Exception:
    import traceback
    traceback.print_exc()
try:
    input("اضغط Enter للإغلاق...")
except (EOFError, KeyboardInterrupt):
    pass
