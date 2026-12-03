#!/usr/bin/env python3
import os, sys
with open("/home/konstantin/Hermes_Workspace/fc_test_log.txt", "w") as f:
    f.write("SCRIPT START\n")
    f.write("Python: " + sys.version + "\n")
    f.write("CWD: " + os.getcwd() + "\n")
    f.flush()
    try:
        import FreeCAD
        f.write("FreeCAD OK: " + str(FreeCAD.Version()) + "\n")
        f.flush()
    except Exception as e:
        f.write("FreeCAD ERROR: " + repr(e) + "\n")
        f.flush()
    f.write("SCRIPT END\n")
    f.flush()
