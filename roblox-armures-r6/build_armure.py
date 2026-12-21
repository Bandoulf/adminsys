"""
Construit une armure : modelisation, depliage UV, cuisson des textures, export FBX/.blend, apercus.

    python build_armure.py glace            (module pip "bpy")
    blender -b -P build_armure.py -- glace  (Blender installe)

Variables : ARMURE_RENDER=0 pour sauter les rendus d'apercu.
Sortie : sortie/<nom>/ (FBX avec textures integrees, textures/*.png, .blend, data.json, apercus)
"""
import importlib.util
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "lib"))
import armure_lib  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
nom = argv[0]
spec = importlib.util.spec_from_file_location(nom, os.path.join(HERE, "armures", nom + ".py"))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
armure_lib.run(mod, os.path.join(HERE, "sortie"), render=os.environ.get("ARMURE_RENDER", "1") != "0")
