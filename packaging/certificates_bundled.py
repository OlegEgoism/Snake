"""Выполняется при запуске собранной игры на Windows и Mac: сертификаты для https.

Windows докачивает корневые сертификаты по мере надобности, а Python видит только
уже скачанные. На Mac собранный Python системных сертификатов не видит совсем.
Поэтому игра везёт свои; сертификаты самой Windows тоже остаются в силе.
"""
import os
import sys

os.environ.setdefault('SSL_CERT_FILE', os.path.join(sys._MEIPASS, 'cacert.pem'))
