"""Busca pública por data, sem chaves nem acesso ao banco de dados."""
import re
from datetime import date
from threading import BoundedSemaphore
from api.common import API
from api.google_flights import GoogleFlights, FreeSearchError

_limit = BoundedSemaphore(2)

class handler(API):
    def do_POST(self):
        # Esta função não usa dispatch: a busca pública não acessa dados administrativos.
        try:
            data = self.body()
            origin = str(data.get('origem','')).strip().upper()
            destination = str(data.get('destino','')).strip().upper()
            if not all(re.fullmatch('[A-Z]{3}', x) for x in (origin,destination)) or origin == destination:
                raise ValueError('Escolha origem e destino distintos com códigos IATA de três letras.')
            departure = date.fromisoformat(str(data.get('data_voo','')))
            if not 0 <= (departure-date.today()).days <= 330:
                raise ValueError('Escolha uma data entre hoje e os próximos 330 dias.')
        except (ValueError, TypeError, KeyError) as exc:
            return self.reply(400, {'error': str(exc) or 'Dados inválidos.'})
        if not _limit.acquire(blocking=False):
            return self.reply(429, {'error':'Há consultas em andamento. Aguarde e tente novamente.'})
        try:
            result = GoogleFlights().offers_on(origin, destination, departure)
            self.reply(200, result)
        except FreeSearchError as exc:
            self.reply(503, {'error': str(exc)})
        except Exception:
            self.reply(503, {'error':'A fonte gratuita não respondeu no formato esperado. Tente novamente mais tarde.'})
        finally:
            _limit.release()
