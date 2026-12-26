"""Выполняется при запуске собранной игры на Linux.

В разных системах сертификаты для https лежат в разных местах, а собранный
Python знает только место из той системы, где его собирали.
"""
import os
import ssl

PLACES = (
    '/etc/ssl/certs/ca-certificates.crt',  # Debian, Ubuntu, Arch
    '/etc/pki/tls/certs/ca-bundle.crt',  # Fedora
    '/etc/pki/ca-trust/extracted/pem/tls-ca-bundle.pem',
    '/etc/ssl/ca-bundle.pem',  # openSUSE
    '/etc/ssl/cert.pem',
)
known = ssl.get_default_verify_paths()
if not known.cafile:
    for place in PLACES:
        if os.path.exists(place):
            os.environ.setdefault('SSL_CERT_FILE', place)
            break
