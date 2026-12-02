"""Fontes de preços. Credenciais ficam somente no servidor."""
import os
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
import requests
from api.amadeus import Amadeus
from api.google_flights import GoogleFlights

class ProviderError(RuntimeError):
    pass

class SerpApi:
    def cheapest_between(self, origin, destination, start, end):
        key = os.environ.get('SERPAPI_API_KEY')
        if not key:
            raise ProviderError('Configure SERPAPI_API_KEY.')
        try:
            response = requests.get('https://serpapi.com/search.json', params={
                'engine': 'google_flights_calendar', 'departure_id': origin,
                'arrival_id': destination, 'date_range_start': start.isoformat(),
                'date_range_end': end.isoformat(), 'type': 2, 'adults': 1,
                'currency': 'BRL', 'hl': 'pt-br', 'gl': 'br', 'api_key': key,
            }, timeout=45)
        except requests.RequestException:
            raise ProviderError('Falha de conexão com o provedor.') from None
        if response.status_code in (401, 403):
            raise ProviderError('Chave SerpApi inválida ou sem permissão.')
        if response.status_code == 429:
            raise ProviderError('Cota ou limite do provedor atingido.')
        if response.status_code != 200:
            raise ProviderError('O provedor não concluiu a consulta.')
        try:
            data = response.json()
        except ValueError:
            raise ProviderError('Resposta inválida do provedor.') from None
        if data.get('error') or data.get('search_metadata', {}).get('status') != 'Success':
            # Não reproduz mensagens externas, que podem conter a chave ou URL autenticada.
            raise ProviderError('A consulta ao provedor falhou. Confira sua conta e cota.')
        params = data.get('search_parameters', {})
        if params.get('currency') != 'BRL' or str(params.get('type')) != '2':
            raise ProviderError('O provedor retornou moeda ou tipo de viagem inesperado.')
        offers = []
        for row in data.get('prices', []):
            try:
                departure = date.fromisoformat(row['outbound_date'])
                price = Decimal(str(row['price']))
                if start <= departure <= end and not row.get('return_date') and price.is_finite() and price > 0:
                    offers.append((price, departure))
            except (ValueError, KeyError, InvalidOperation, TypeError):
                continue
        return min(offers) if offers else None

def provider_name():
    return os.getenv('FLIGHT_PROVIDER', 'google').lower()

def required_credentials():
    name = provider_name()
    if name == 'google':
        return ()
    if name == 'serpapi':
        return ('SERPAPI_API_KEY',)
    if name == 'amadeus':
        return ('AMADEUS_CLIENT_ID', 'AMADEUS_CLIENT_SECRET')
    raise ValueError('FLIGHT_PROVIDER deve ser google, serpapi ou amadeus.')

class LegacyAmadeus:
    def __init__(self):
        self.client = Amadeus()
    def cheapest_between(self, origin, destination, start, end):
        offers = []
        for offset in range((end-start).days + 1):
            departure = start + timedelta(days=offset)
            price = self.client.cheapest(origin, destination, departure)
            if price is not None:
                offers.append((price, departure))
        return min(offers) if offers else None

def get_provider():
    required_credentials()
    if provider_name() == 'google':
        return GoogleFlights()
    return SerpApi() if provider_name() == 'serpapi' else LegacyAmadeus()
