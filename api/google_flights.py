"""Leitura de páginas públicas Google Voos; sem API oficial, chave ou serviços pagos."""
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
from threading import Lock
from time import monotonic
from urllib.parse import urlencode
import requests

class FreeSearchError(RuntimeError):
    pass

_cache = {}
_cache_lock = Lock()

def parse_google_html(html):
    """Lê os grupos principais e adicionais; não descarta o grupo de menores tarifas."""
    import json
    from selectolax.lexbor import LexborHTMLParser
    from types import SimpleNamespace as Record
    script = LexborHTMLParser(html).css_first(r"script.ds\:1")
    if script is None:
        raise FreeSearchError('A página gratuita não contém dados de voos legíveis.')
    text = script.text().split('data:',1)[1].rsplit(',',1)[0]
    payload = json.loads(text)
    rows = []
    # O parser da dependência só lê [3][0]. O grupo [2][0] também contém voos,
    # inclusive ofertas mais baratas destacadas pelo Google.
    for index in (2, 3):
        group = payload[index] if len(payload) > index else None
        if isinstance(group, list) and group and isinstance(group[0], list):
            rows.extend(group[0])
    result = []
    for row in rows:
        try:
            price = Decimal(str(row[1][0][1]))
            if not price.is_finite() or price <= 0:
                continue
            data = row[0]
            companies = data[1]
            if not isinstance(companies,list) or not all(isinstance(name,str) for name in companies):
                continue
            legs = []
            for leg in data[2]:
                def clock(raw):
                    values = list(raw or []) + [None,None]
                    return (values[0] or 0, values[1] or 0)
                # Emissões, modelo do avião e outros extras são opcionais e não
                # devem fazer uma tarifa válida desaparecer da comparação.
                departure_date = tuple(leg[20])
                arrival_date = tuple(leg[21])
                date(*departure_date); date(*arrival_date)
                legs.append(Record(from_airport=Record(code=leg[3]), to_airport=Record(code=leg[6]),
                                   departure=Record(date=departure_date,time=clock(leg[8])),
                                   arrival=Record(date=arrival_date,time=clock(leg[10]))))
            if legs:
                result.append(Record(price=price,airlines=companies,flights=legs))
        except (IndexError, TypeError, AttributeError, ValueError, InvalidOperation):
            continue
    if rows and not result:
        raise FreeSearchError('A fonte retornou opções, mas nenhuma tarifa pôde ser lida com segurança. Confira no Google Voos.')
    if not rows and not (len(payload) > 3 and isinstance(payload[3],list)):
        raise FreeSearchError('A fonte não retornou os grupos de preços esperados.')
    return result

class GoogleFlights:
    def offers_on(self, origin, destination, departure):
        from fast_flights import FlightQuery, Passengers, create_query
        key = (origin, destination, departure.isoformat())
        with _cache_lock:
            cached = _cache.get(key)
            if cached and monotonic() - cached[0] < 300:
                return {**cached[1], 'cache': True}
        query = create_query(flights=[FlightQuery(date=departure.isoformat(), from_airport=origin, to_airport=destination)],
                             seat='economy', trip='one-way', passengers=Passengers(adults=1), currency='BRL', language='pt-BR')
        params = {**query.params(), 'gl': 'br'}
        url = 'https://www.google.com/travel/flights?' + urlencode(params)
        try:
            response = requests.get('https://www.google.com/travel/flights', params=params, timeout=20, headers={'User-Agent':'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/145.0.0.0 Safari/537.36', 'Accept-Language':'pt-BR,pt;q=0.9,en;q=0.8'})
            response.raise_for_status()
            if 'consent.google.com' in response.url or 'sorry' in response.url:
                raise FreeSearchError('A fonte gratuita pediu verificação. Abra a busca no Google Voos.')
            if len(response.content) > 8_000_000:
                raise FreeSearchError('Resposta da fonte gratuita maior que o esperado.')
            try:
                rows = parse_google_html(response.text)
            except Exception:
                # Algumas respostas localizadas vêm com erro de dados, sem bloqueio HTTP.
                # Uma única tentativa em inglês, mantendo BRL e a mesma rota/data.
                response = requests.get('https://www.google.com/travel/flights',
                    params={**params, 'hl':'en'}, timeout=20,
                    headers={'User-Agent':'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/145.0.0.0 Safari/537.36'})
                response.raise_for_status()
                if 'consent.google.com' in response.url or 'sorry' in response.url:
                    raise FreeSearchError('A fonte gratuita pediu verificação. Abra a busca no Google Voos.')
                if len(response.content) > 8_000_000:
                    raise FreeSearchError('Resposta da fonte gratuita maior que o esperado.')
                rows = parse_google_html(response.text)
        except FreeSearchError:
            raise
        except requests.HTTPError:
            raise FreeSearchError('A fonte gratuita recusou a consulta (HTTP %s). Tente novamente mais tarde ou abra o Google Voos.' % response.status_code) from None
        except requests.RequestException as exc:
            raise FreeSearchError('Falha de comunicação com a fonte gratuita (%s). Tente novamente mais tarde.' % type(exc).__name__) from None
        except Exception as exc:
            raise FreeSearchError('A página da fonte gratuita não trouxe preços legíveis (%s). Tente novamente mais tarde ou abra o Google Voos.' % type(exc).__name__) from None
        offers = []
        seen = set()
        for flight in rows:
            legs = flight.flights
            try:
                price = Decimal(str(flight.price))
            except (InvalidOperation, ValueError, TypeError):
                continue
            if not legs or not price.is_finite() or price <= 0:
                continue
            if legs[0].from_airport.code != origin or legs[-1].to_airport.code != destination or date(*legs[0].departure.date) != departure:
                continue
            companies = ', '.join(flight.airlines)
            schedule = '%02d:%02d' % legs[0].departure.time
            itinerary = tuple((leg.from_airport.code, leg.to_airport.code,
                               tuple(leg.departure.date), tuple(leg.departure.time),
                               tuple(leg.arrival.date), tuple(leg.arrival.time)) for leg in legs)
            identity = (str(price), companies, itinerary)
            if identity in seen:
                continue
            seen.add(identity)
            arrival = '%02d:%02d' % legs[-1].arrival.time
            offers.append({'preco': str(price), 'companhias': companies, 'saida': schedule,
                           'chegada': arrival, 'data_chegada': date(*legs[-1].arrival.date).isoformat(),
                           'conexoes': len(legs)-1,
                           'aeroportos_conexao': [leg.to_airport.code for leg in legs[:-1]],
                           'data_voo': departure.isoformat()})
        offers.sort(key=lambda item: Decimal(item['preco']))
        from datetime import datetime, timezone
        result = {'ofertas': offers[:30], 'origem': origin, 'destino': destination, 'moeda': 'BRL',
                  'consultado_em': datetime.now(timezone.utc).isoformat(), 'url_busca': url,
                  'fonte': 'Google Voos · leitura não oficial', 'cache': False}
        with _cache_lock:
            if len(_cache) >= 64:
                oldest = min(_cache, key=lambda k: _cache[k][0])
                _cache.pop(oldest)
            _cache[key] = (monotonic(), result)
        return result

    def cheapest_between(self, origin, destination, start, end):
        offers = []
        for offset in range((end-start).days + 1):
            departure = start + timedelta(days=offset)
            result = self.offers_on(origin, destination, departure)
            for row in result['ofertas']:
                offers.append((Decimal(row['preco']), departure))
        return min(offers) if offers else None
