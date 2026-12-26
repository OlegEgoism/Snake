"""Выполняется при запуске собранной игры на Windows: добавляет сертификаты для https.

Windows докачивает корневые сертификаты по мере надобности, а Python видит только
уже скачанные. Сертификаты самой Windows при этом тоже остаются в силе.
"""
import os
import sys

os.environ.setdefault('SSL_CERT_FILE', os.path.join(sys._MEIPASS, 'cacert.pem'))
