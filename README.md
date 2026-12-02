# Flex · Monitor de Passagens

Painel HTML/CSS/JS com Python Serverless na Vercel e PostgreSQL. O monitor busca preços de **ida, um adulto, em BRL**. O modo demonstração contém dados fictícios e é separado da operação real.

## Estado e primeiro acesso real

O site pode estar publicado sem estar conectado ao banco ou à fonte de tarifas. A página mostra quais configurações estão presentes. Essas indicações verificam **presença**, não validade das chaves.

1. Crie uma conta em https://serpapi.com/users/sign_up e obtenha sua chave em ambiente privado. Confira plano e cota antes de usar.
2. Na Vercel, em Settings → Environment Variables do projeto, defina:

| Variável | Conteúdo |
|---|---|
| `ADMIN_TOKEN` | Senha longa e aleatória para o painel; nunca inclua no repositório |
| `DATABASE_URL` | Conexão PostgreSQL; pode usar um banco Aiven ativo |
| `SERPAPI_API_KEY` | Chave privada SerpApi |
| `FLIGHT_PROVIDER` | `serpapi` |
| `AIVEN_CA_CERT` | Opcional: PEM da CA privada Aiven, quando aplicável |

3. Faça **Redeploy** na Vercel para aplicar as variáveis.
4. Entre no painel com a senha definida em `ADMIN_TOKEN`. Se as tabelas ainda não existirem, clique em **Preparar banco e abrir painel**. Essa ação autenticada cria as tabelas do `schema.sql`, sem excluir dados existentes.
5. Cadastre uma rota com datas futuras e clique em **Consultar preço**. A consulta manual consome uma busca de calendário na conta SerpApi. Se encontrar preço, grava o histórico e atualiza o gráfico. O Telegram fica desativado.

Não envie senhas/chaves no chat. `ADMIN_TOKEN` é segredo de servidor; a sessão da aba o envia no cabeçalho Authorization. A demonstração não revela esse segredo nem permite acessar dados reais.

## Origem dos preços

A integração recomendada é **SerpApi Google Flights Calendar**. Uma chamada consulta o intervalo da rota (até 31 dias), e o sistema salva o menor preço válido retornado, com data do voo e horário da consulta. Não há scraping próprio implementado. SerpApi é um terceiro que oferece extração estruturada do calendário Google Voos; não é uma API oficial de reservas do Google.

Documentação: https://serpapi.com/google-flights-calendar-api

Os valores do calendário são indicativos e sujeitos a atualização, cobertura do provedor e disponibilidade. Não há compra, reserva, confirmação de tarifa nem emissão de bilhete. Confira preço final, bagagem e condições antes de comprar. A requisição pode usar cache do provedor; a data de consulta é o horário de recebimento pelo sistema, não garantia de que a companhia recalculou a tarifa naquele instante.

O código legado Amadeus foi mantido para contas que ainda tenham acesso contratado. Para novas contas, não siga as instruções antigas de cadastro Self-Service: o site oficial atualmente informa que esse portal foi descontinuado. Fonte: https://developers.amadeus.com/api-catalog. Amadeus só deve ser selecionado explicitamente com `FLIGHT_PROVIDER=amadeus` e credenciais válidas.

## Sugestões de aeroportos

Cidades e aeroportos brasileiros comuns são sugeridos localmente sem consumir consultas de tarifas. Qualquer outro código IATA de três letras pode ser digitado diretamente; sua disponibilidade depende do provedor. A lista local não representa todos os aeroportos do mundo.

## Robô automático (sem Telegram)

No GitHub, **Settings → Secrets and variables → Actions → Secrets**, configure:

- `DATABASE_URL`
- `SERPAPI_API_KEY`
- `AIVEN_CA_CERT`, se necessário

As configurações da Vercel **não são copiadas automaticamente** para o GitHub Actions.

O workflow executa **uma vez ao dia às 06:17 de Brasília (09:17 UTC)**, e permite execução manual em Actions → Monitor de passagens → Run workflow. Horários agendados do GitHub podem atrasar. O robô salva o histórico mesmo sem Telegram.

O limite inicial é de **quatro rotas por execução**, selecionando primeiro as que não foram consultadas ou cuja última cotação é mais antiga. Rotas sem ofertas também ficam prioritárias por não terem cotação; revise-as se isso impedir a rotação desejada. Com mais de quatro rotas, não se garante que todas sejam consultadas diariamente. Ajuste `MAX_ROUTES_PER_RUN` em Variables conforme sua cota.

Uma execução diária com quatro rotas usa até 124 chamadas de calendário em um mês de 31 dias, além de consultas manuais, reexecuções e usos externos da mesma chave. Isso limita o consumo por execução; **não é bloqueio de cobrança nem um teto mensal**. Gerencie cota/plano no provedor. Não usamos `no_cache=true` nem contratamos planos automaticamente.

## Banco e TLS

As tabelas de passagens têm nomes próprios (`rotas_monitoradas`, `historico_precos`). Excluir uma rota também exclui seu histórico. Faça backup conforme necessário. O preparo é para instalação nova e não migra versões antigas incompatíveis das tabelas.

Conexões exigem TLS. Com `AIVEN_CA_CERT`, a conexão valida certificado e hostname (`verify-full`). Sem ele, usa `sslmode=require` para criptografia; para verificação de identidade, configure a CA correspondente. A presença de uma URL não prova que o banco está ligado ou que a rede permite conexão.

As conexões HTTP com PostgreSQL são fechadas ao fim de cada operação, evitando que requisições deixem conexões abertas no serviço.

## Publicação e desenvolvimento

Na Vercel: importar a raiz como **Other**; o `vercel.json` declara arquivos estáticos e funções Python explicitamente. Não selecione apenas `public` como raiz. Não é necessário Build Command personalizado.

Localmente:

```sh
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Preencha .env privadamente.
python scripts/dev_server.py
# http://localhost:3000
python -m unittest discover -s tests -v
python -m scripts.buscador_alertas
```

## API

- `GET /api/configuracao`: flags públicas de presença de configuração, sem valores secretos.
- `POST /api/configuracao`: com Authorization, verificar/preparar tabelas.
- `GET/POST/PUT/DELETE /api/rotas`: CRUD com Authorization.
- `POST /api/consulta`: com Authorization, consulta e salva preço de `rota_id`.
- `GET /api/historico`: com Authorization, histórico filtrado por destino/dias.
- `GET /api/aeroportos?q=...`: com Authorization, sugestões locais.

## Validação e limites

Testes cobrem autenticação, validação de rotas, calendário BRL/ida, seleção de menor preço, erros sem exposição de chave, sugestões e execução do robô sem Telegram. Respostas de tarifas e banco são simuladas nos testes automatizados. Uma cotação real de ponta a ponta depende das credenciais do usuário e não pode ser validada antes dessa conexão.
