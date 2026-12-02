import os
import unittest
from datetime import date
from decimal import Decimal
from unittest.mock import patch, MagicMock
from api.providers import SerpApi, ProviderError
from api.configuracao import flags
from api.aeroportos import suggestions

class SetupTests(unittest.TestCase):
    def test_flags_do_not_return_secret_values(self):
        with patch.dict(os.environ,{'ADMIN_TOKEN':'segredo-teste','DATABASE_URL':'postgres://secret','SERPAPI_API_KEY':'chave-teste','FLIGHT_PROVIDER':'serpapi'},clear=True):
            result=flags()
        self.assertTrue(result['painel']);self.assertTrue(result['tarifas_configuradas'])
        self.assertNotIn('segredo-teste',str(result));self.assertNotIn('postgres://secret',str(result))
    def test_brazil_airports_without_api(self):
        self.assertEqual(suggestions('goiania')[0]['codigo'],'GYN')
        self.assertEqual(suggestions('Maceió')[0]['codigo'],'MCZ')

class CalendarTests(unittest.TestCase):
    def search(self, data, status=200):
        response=MagicMock(status_code=status);response.json.return_value=data
        with patch.dict(os.environ,{'SERPAPI_API_KEY':'segredo-teste'}),patch('api.providers.requests.get',return_value=response) as get:
            result=SerpApi().cheapest_between('GYN','MCZ',date(2027,1,1),date(2027,1,3))
        params=get.call_args.kwargs['params']
        self.assertEqual(params['currency'],'BRL');self.assertEqual(params['type'],2)
        return result
    def payload(self, prices):
        return {'search_metadata':{'status':'Success'},'search_parameters':{'currency':'BRL','type':'2'},'prices':prices}
    def test_minimum_ignores_invalid_or_outside_window(self):
        result=self.search(self.payload([{'outbound_date':'2027-01-02','price':800},{'outbound_date':'2027-01-03','price':700},{'outbound_date':'2026-12-31','price':1},{'outbound_date':'2027-01-01','price':'NaN'}]))
        self.assertEqual(result,(Decimal('700'),date(2027,1,3)))
    def test_no_prices(self):
        self.assertIsNone(self.search(self.payload([])))
    def test_unexpected_currency(self):
        data=self.payload([]);data['search_parameters']['currency']='USD'
        with self.assertRaises(ProviderError):self.search(data)
    def test_error_message_is_redacted(self):
        with self.assertRaises(ProviderError) as error:self.search({'error':'https://api/?key=segredo-teste'})
        self.assertNotIn('segredo-teste',str(error.exception))
    def test_quota_error(self):
        with self.assertRaisesRegex(ProviderError,'Cota'):self.search({},429)

class ManualQuoteTests(unittest.TestCase):
    def make_handler(self):
        from api.consulta import handler
        obj=object.__new__(handler)
        obj.body=MagicMock(return_value={'rota_id':1})
        obj.dispatch=lambda action:setattr(obj,"result",action())
        return obj
    def test_manual_quote_is_saved(self):
        from api import consulta
        route={'id':1,'origem':'GYN','destino':'MCZ','data_inicio':date.today(),'data_fim':date.today()}
        conn=MagicMock();conn.__enter__.return_value=conn
        cur=conn.cursor.return_value.__enter__.return_value
        cur.fetchone.side_effect=[route,route,{'preco':Decimal('800')}]
        provider=MagicMock();provider.cheapest_between.return_value=(Decimal('800'),date.today())
        with patch.object(consulta,'db',return_value=conn),patch.object(consulta,'get_provider',return_value=provider):
            obj=self.make_handler();obj.do_POST();result=obj.result
        self.assertTrue(result['encontrado'])
        self.assertTrue(any('INSERT INTO historico_precos' in c.args[0] for c in cur.execute.call_args_list))
        self.assertEqual(conn.close.call_count,2)
    def test_changed_route_is_not_saved(self):
        from api import consulta
        route={'id':1,'origem':'GYN','destino':'MCZ','data_inicio':date.today(),'data_fim':date.today()}
        conn=MagicMock();conn.__enter__.return_value=conn
        cur=conn.cursor.return_value.__enter__.return_value
        cur.fetchone.side_effect=[route,{**route,'destino':'SSA'}]
        provider=MagicMock();provider.cheapest_between.return_value=(Decimal('800'),date.today())
        with patch.object(consulta,'db',return_value=conn),patch.object(consulta,'get_provider',return_value=provider),self.assertRaisesRegex(ValueError,'alterada'):
            self.make_handler().do_POST()
        self.assertFalse(any('INSERT' in c.args[0] for c in cur.execute.call_args_list))
    def test_prepare_database_requires_auth(self):
        from api.configuracao import handler
        obj=object.__new__(handler);obj.headers={};obj.reply=MagicMock();obj.body=MagicMock()
        with patch.dict(os.environ,{'ADMIN_TOKEN':'segredo'}):obj.do_POST()
        self.assertEqual(obj.reply.call_args.args[0],401);obj.body.assert_not_called()
