import sys

if len(sys.argv) > 1 and sys.argv[1] == "bridge":
    del sys.argv[1]
    import bridge
else:
    import run
