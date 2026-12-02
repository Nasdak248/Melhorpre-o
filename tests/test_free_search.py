import unittest
from datetime import date, timedelta
from types import SimpleNamespace as NS
from unittest.mock import patch, MagicMock
from api.google_flights import GoogleFlights, FreeSearchError, _cache
from api.pesquisar import handler

class FreeSourceTests(unittest.TestCase):
    def setUp(self):_cache.clear()
    def flight(self, price=1200, origin='GYN', destination='MCZ', day=(2027,1,15)):
        return NS(price=price,airlines=['Companhia de teste'],flights=[NS(from_airport=NS(code=origin),to_airport=NS(code=destination),departure=NS(date=day,time=(8,30)))])
    def response(self):return NS(status_code=200,content=b'<html>',text='<html>',url='https://www.google.com/travel/flights',raise_for_status=lambda:None)
    def test_real_result_format_route_filter_and_cache(self):
        with patch('api.google_flights.requests.get',return_value=self.response()) as get,patch('fast_flights.parser.parse',return_value=[self.flight(1200),self.flight(900),self.flight(1,origin='BSB')]):
            provider=GoogleFlights();result=provider.offers_on('GYN','MCZ',date(2027,1,15));cached=provider.offers_on('GYN','MCZ',date(2027,1,15))
        self.assertEqual(result['ofertas'][0]['preco'],'900');self.assertEqual(len(result['ofertas']),2)
        self.assertEqual(result['moeda'],'BRL');self.assertTrue(cached['cache']);self.assertEqual(get.call_count,1)
        self.assertEqual(get.call_args.kwargs['params']['curr'],'BRL')
    def test_unpriced_options_do_not_discard_valid_fares(self):
        from api.google_flights import parse_google_html
        import json
        payload=[None]*8
        payload[3]=[[[None,[[None]]],[None,[[None,726]]]]]
        html='<script class="ds:1">data:'+json.dumps(payload)+',</script>'
        with patch('fast_flights.parser.parse',side_effect=IndexError()),patch('fast_flights.parser.parse_js',return_value=[self.flight(726)]) as parser:
            rows=parse_google_html(html)
        self.assertEqual(len(rows),1);self.assertEqual(rows[0].price,726);self.assertEqual(parser.call_count,1)
    def test_parse_failure_never_returns_fake_prices(self):
        with patch('api.google_flights.requests.get',return_value=self.response()),patch('fast_flights.parser.parse',side_effect=AttributeError('page changed')),self.assertRaises(FreeSearchError):
            GoogleFlights().offers_on('GYN','MCZ',date(2027,1,15))
    def test_public_search_does_not_need_admin_or_database(self):
        obj=object.__new__(handler);obj.body=lambda:{'origem':'GYN','destino':'MCZ','data_voo':(date.today()+timedelta(days=10)).isoformat()};obj.reply=MagicMock()
        with patch('api.pesquisar.GoogleFlights') as provider:
            provider.return_value.offers_on.return_value={'ofertas':[]};obj.do_POST()
        self.assertEqual(obj.reply.call_args.args[0],200)
    def test_bad_input_never_requests_source(self):
        obj=object.__new__(handler);obj.body=lambda:{'origem':'http://invalid','destino':'MCZ','data_voo':'2027-01-15'};obj.reply=MagicMock()
        with patch('api.pesquisar.GoogleFlights') as provider:obj.do_POST();provider.assert_not_called()
        self.assertEqual(obj.reply.call_args.args[0],400)
