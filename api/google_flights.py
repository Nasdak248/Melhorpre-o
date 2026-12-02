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
    """Ignora opções sem preço em vez de perder todas as tarifas válidas da página."""
    from fast_flights.parser import parse, parse_js
    try:
        return parse(html)
    except (IndexError, TypeError, AttributeError, ValueError, InvalidOperation):
        import json
        from selectolax.lexbor import LexborHTMLParser
        script = LexborHTMLParser(html).css_first(r"script.ds\:1")
        if script is None:
            raise FreeSearchError('A página gratuita não contém dados de voos legíveis.')
        text = script.text().split('data:',1)[1].rsplit(',',1)[0]
        payload = json.loads(text)
        rows = payload[3][0]
        if rows is None:
            return []
        result = []
        for row in rows:
            try:
                # Algumas opções são retornadas sem tarifa; o parser original não as ignora.
                price = Decimal(str(row[1][0][1]))
                if not price.is_finite() or price <= 0:
                    continue
                single = list(payload)
                single[3] = list(payload[3])
                single[3][0] = [row]
                result.extend(parse_js('data:' + json.dumps(single) + ','))
            except (IndexError, TypeError, AttributeError, ValueError, InvalidOperation):
                continue
        if rows and not result:
            raise FreeSearchError('A fonte retornou opções, mas nenhuma tarifa pôde ser lida com segurança. Confira no Google Voos.')
        return result

class GoogleFlights:
    def offers_on(self, origin, destination, departure):
        from fast_flights import FlightQuery, Passengers, create_query
        key = (origin, destination, departure.isoformat())
        with _cache_lock:
            cached = _cache.get(key)
            if cached and monotonic() - cached[0] < 900:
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
            identity = (str(price), companies, schedule, len(legs))
            if identity in seen:
                continue
            seen.add(identity)
            offers.append({'preco': str(price), 'companhias': companies, 'saida': schedule,
                           'conexoes': len(legs)-1, 'data_voo': departure.isoformat()})
        offers.sort(key=lambda item: Decimal(item['preco']))
        from datetime import datetime, timezone
        result = {'ofertas': offers[:15], 'origem': origin, 'destino': destination, 'moeda': 'BRL',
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
