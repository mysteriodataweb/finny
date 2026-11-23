"""Backend Finny."""
import os
import sys

# Sous Windows, Smart App Control bloque les extensions compilées récentes de SQLAlchemy
# (« Une stratégie de contrôle d'application a bloqué ce fichier »). SQLAlchemy dispose
# d'une version 100 % Python de ces modules : on l'active avant tout import de SQLAlchemy.
# Sans effet sur Render (Linux).
if sys.platform == "win32":
    os.environ.setdefault("DISABLE_SQLALCHEMY_CEXT_RUNTIME", "1")
