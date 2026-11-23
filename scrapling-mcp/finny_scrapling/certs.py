"""Certificats pour curl_cffi (moteur HTTP de Scrapling) sous Windows.

curl_cffi n'utilise pas le magasin de certificats de Windows. Si un antivirus inspecte le HTTPS
(ex. Avast Web Shield, qui installe sa propre autorité racine dans Windows), toutes les requêtes
échouent avec « unable to get local issuer certificate ».

On construit donc un fichier = certificats standard (certifi) + autorités racines du magasin Windows,
et on le désigne via CURL_CA_BUNDLE. La vérification TLS reste ACTIVE.
Doit être appelé AVANT l'import de curl_cffi / scrapling (curl_cffi lit la variable à l'import).
Sans effet hors Windows (Render/Linux utilise le magasin du système).
"""
from __future__ import annotations

import os
import ssl
import sys
from pathlib import Path

BUNDLE = Path(__file__).resolve().parent.parent / ".certs" / "ca-bundle.pem"


def install_windows_ca_bundle() -> Path | None:
    # Note : sur ce PC, l'installateur de PostgreSQL 18 définit CURL_CA_BUNDLE pour toute la machine
    # (son propre fichier, sans l'autorité d'Avast). On la remplace pour CE processus uniquement.
    if sys.platform != "win32" or os.environ.get("FINNY_KEEP_CA_BUNDLE") == "1":
        return None
    import certifi

    pems = [Path(certifi.where()).read_text(encoding="ascii")]
    for store in ("ROOT", "CA"):
        for cert, encoding, _trust in ssl.enum_certificates(store):  # API standard Windows de Python
            if encoding == "x509_asn":
                pems.append(ssl.DER_cert_to_PEM_cert(cert))
    BUNDLE.parent.mkdir(exist_ok=True)
    BUNDLE.write_text("\n".join(pems), encoding="ascii")
    os.environ["CURL_CA_BUNDLE"] = str(BUNDLE)
    return BUNDLE
