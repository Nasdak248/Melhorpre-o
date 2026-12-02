from contextlib import closing
"""Diagnóstico de configuração sem expor valores secretos."""
import os
from api.common import API, db
from api.providers import provider_name, required_credentials
from api.database import SCHEMA

def flags():
    try:
        keys = required_credentials()
    except ValueError:
        keys = ()
    return {'painel': bool(os.getenv('ADMIN_TOKEN')), 'banco_configurado': bool(os.getenv('DATABASE_URL')),
            'provedor': provider_name(), 'tarifas_configuradas': provider_name() == 'google' or (bool(keys) and all(os.getenv(k) for k in keys))}

class handler(API):
    def do_GET(self):
        # Público: somente presença das configurações. Não testa conexão nem expõe valores.
        self.reply(200, flags())

    def do_POST(self):
        def action():
            command = self.body().get('acao')
            with closing(db()) as conn, conn, conn.cursor() as cur:
                if command == 'preparar_banco':
                    cur.execute(SCHEMA)
                elif command != 'verificar_banco':
                    raise ValueError('Ação inválida.')
                cur.execute("SELECT to_regclass('public.rotas_monitoradas') AS rotas, to_regclass('public.historico_precos') AS historico")
                row = cur.fetchone()
                return {'ok': bool(row['rotas'] and row['historico'])}
        self.dispatch(action)
