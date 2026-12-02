import unittest
from datetime import date, timedelta
from types import SimpleNamespace as NS
from unittest.mock import patch, MagicMock
from api.google_flights import GoogleFlights, FreeSearchError, _cache
from api.pesquisar import handler

class FreeSourceTests(unittest.TestCase):
    def setUp(self):_cache.clear()
    def flight(self, price=1200, origin='GYN', destination='MCZ', day=(2027,1,15)):
        return NS(price=price,airlines=['Companhia de teste'],flights=[NS(from_airport=NS(code=origin),to_airport=NS(code=destination),departure=NS(date=day,time=(8,30)),arrival=NS(date=day,time=(10,30)))])
    def response(self):return NS(status_code=200,content=b'<html>',text='<html>',url='https://www.google.com/travel/flights',raise_for_status=lambda:None)
    def test_real_result_format_route_filter_and_cache(self):
        with patch('api.google_flights.requests.get',return_value=self.response()) as get,patch('api.google_flights.parse_google_html',return_value=[self.flight(1200),self.flight(900),self.flight(1,origin='BSB')]):
            provider=GoogleFlights();result=provider.offers_on('GYN','MCZ',date(2027,1,15));cached=provider.offers_on('GYN','MCZ',date(2027,1,15))
        self.assertEqual(result['ofertas'][0]['preco'],'900');self.assertEqual(len(result['ofertas']),2)
        self.assertEqual(result['moeda'],'BRL');self.assertTrue(cached['cache']);self.assertEqual(get.call_count,1)
        self.assertEqual(get.call_args.kwargs['params']['curr'],'BRL')
    def test_unpriced_options_and_missing_carbon_do_not_discard_valid_fares(self):
        from api.google_flights import parse_google_html
        from pathlib import Path
        import json
        html=(Path(__file__).parent/'fixtures/google_groups.html').read_text()
        payload=json.loads(html.split('data:',1)[1].rsplit(',',1)[0])
        payload[2][0][0][0][22]=None
        payload[2][0].insert(0,[None,[[None]]])
        rows=parse_google_html('<script class="ds:1">data:'+json.dumps(payload)+',</script>')
        self.assertEqual(sorted(f.price for f in rows),[517,715])
    def test_dedup_preserves_different_arrival_times(self):
        first=self.flight(900);second=self.flight(900)
        second.flights[0].arrival.time=(11,30)
        with patch('api.google_flights.requests.get',return_value=self.response()),patch('api.google_flights.parse_google_html',return_value=[first,first,second]):
            result=GoogleFlights().offers_on('GYN','MCZ',date(2027,1,15))
        self.assertEqual(len(result['ofertas']),2)
    def test_parse_failure_never_returns_fake_prices(self):
        with patch('api.google_flights.requests.get',return_value=self.response()),patch('api.google_flights.parse_google_html',side_effect=AttributeError('page changed')),self.assertRaises(FreeSearchError):
            GoogleFlights().offers_on('GYN','MCZ',date(2027,1,15))
    def test_lowest_price_from_main_group_is_not_lost(self):
        from pathlib import Path
        from api.google_flights import parse_google_html
        html=(Path(__file__).parent/'fixtures/google_groups.html').read_text()
        rows=parse_google_html(html)
        self.assertEqual(sorted(f.price for f in rows),[517,715])
        response=self.response();response.text=html
        with patch('api.google_flights.requests.get',return_value=response):
            result=GoogleFlights().offers_on('BSB','REC',date(2027,1,25))
        self.assertEqual(result['ofertas'][0]['preco'],'517')
        self.assertEqual(result['ofertas'][0]['aeroportos_conexao'],['GRU','FEN'])
        self.assertEqual(result['ofertas'][0]['chegada'],'14:35')
    def test_public_search_does_not_need_admin_or_database(self):
        obj=object.__new__(handler);obj.body=lambda:{'origem':'GYN','destino':'MCZ','data_voo':(date.today()+timedelta(days=10)).isoformat()};obj.reply=MagicMock()
        with patch('api.pesquisar.GoogleFlights') as provider:
            provider.return_value.offers_on.return_value={'ofertas':[]};obj.do_POST()
        self.assertEqual(obj.reply.call_args.args[0],200)
    def test_bad_input_never_requests_source(self):
        obj=object.__new__(handler);obj.body=lambda:{'origem':'http://invalid','destino':'MCZ','data_voo':'2027-01-15'};obj.reply=MagicMock()
        with patch('api.pesquisar.GoogleFlights') as provider:obj.do_POST();provider.assert_not_called()
        self.assertEqual(obj.reply.call_args.args[0],400)
