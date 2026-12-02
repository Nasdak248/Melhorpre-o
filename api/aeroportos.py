import unicodedata
from urllib.parse import urlparse, parse_qs
from api.common import API

# Sugestões locais não consomem cota de tarifas; qualquer outro IATA continua aceito.
AIRPORTS = [
 ('GYN','Goiânia'),('BSB','Brasília'),('VCP','Campinas'),('GRU','São Paulo Guarulhos'),
 ('CGH','São Paulo Congonhas'),('MCZ','Maceió'),('SSA','Salvador'),('REC','Recife'),
 ('FOR','Fortaleza'),('NAT','Natal'),('JPA','João Pessoa'),('AJU','Aracaju'),('SLZ','São Luís'),
 ('THE','Teresina'),('BPS','Porto Seguro'),('IOS','Ilhéus'),('BHZ','Belo Horizonte'),
 ('CNF','Belo Horizonte Confins'),('GIG','Rio de Janeiro Galeão'),('SDU','Rio de Janeiro Santos Dumont'),
 ('VIX','Vitória'),('CWB','Curitiba'),('FLN','Florianópolis'),('POA','Porto Alegre'),
 ('CGB','Cuiabá'),('CGR','Campo Grande'),('PMW','Palmas'),('BEL','Belém'),('MAO','Manaus'),
 ('PVH','Porto Velho'),('RBR','Rio Branco'),('BVB','Boa Vista'),('MCP','Macapá'),('FEN','Fernando de Noronha'),
 ('IGU','Foz do Iguaçu'),('UDI','Uberlândia'),('RAO','Ribeirão Preto'),('PNZ','Petrolina')]

def normalize(text):
    return ''.join(c for c in unicodedata.normalize('NFD', text.upper()) if not unicodedata.combining(c))

def suggestions(keyword):
    term = normalize(keyword)
    return [{'codigo': code, 'nome': name, 'cidade': name} for code, name in AIRPORTS if term in code or term in normalize(name)][:12]

class handler(API):
    def do_GET(self):
        def action():
            keyword = parse_qs(urlparse(self.path).query).get('q',[''])[0].strip()
            if not 2 <= len(keyword) <= 60:
                raise ValueError('Digite entre 2 e 60 caracteres.')
            return suggestions(keyword)
        try:
            self.reply(200, action())
        except ValueError as exc:
            self.reply(400, {'error': str(exc)})
