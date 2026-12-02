from contextlib import closing
from datetime import date, datetime, timezone
from api.common import API, db
from api.providers import get_provider, ProviderError, provider_name
from api.google_flights import FreeSearchError

class handler(API):
    def do_POST(self):
        def action():
            route_id = int(self.body()['rota_id'])
            with closing(db()) as conn, conn, conn.cursor() as cur:
                cur.execute('SELECT * FROM rotas_monitoradas WHERE id=%s', (route_id,))
                route = cur.fetchone()
            if not route:
                raise ValueError('Rota não encontrada.')
            start, end = max(route['data_inicio'], date.today()), route['data_fim']
            if start > end:
                raise ValueError('Atualize as datas: o período da rota já terminou.')
            if provider_name() == 'google' and (end-start).days > 2:
                raise ValueError('Para consultar manualmente a fonte gratuita, use um intervalo de até três dias. O robô pode verificar intervalos maiores.')
            try:
                offer = get_provider().cheapest_between(route['origem'], route['destino'], start, end)
            except (ProviderError, FreeSearchError) as exc:
                raise ValueError(str(exc)) from None
            if offer is None:
                return {'encontrado': False}
            price, departure = offer
            with closing(db()) as conn, conn, conn.cursor() as cur:
                cur.execute('SELECT * FROM rotas_monitoradas WHERE id=%s FOR UPDATE', (route_id,))
                if cur.fetchone() != route:
                    raise ValueError('A rota foi alterada durante a consulta. Consulte novamente.')
                cur.execute('''INSERT INTO historico_precos
                    (rota_id, origem, destino, data_voo, preco, data_consulta)
                    VALUES (%s,%s,%s,%s,%s,%s) RETURNING *''',
                    (route_id, route['origem'], route['destino'], departure, price, datetime.now(timezone.utc)))
                return {'encontrado': True, 'cotacao': cur.fetchone()}
        self.dispatch(action)
