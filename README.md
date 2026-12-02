# Flex · Busca gratuita de passagens

Consulta de páginas públicas do **Google Voos**, sem conta de tarifas, chave de API ou serviço pago. Pesquisa de **ida, um adulto, em BRL**. A primeira tela já permite consultar origem, destino e data, sem senha e sem banco.

## Usar online

1. Abra o site publicado.
2. Informe origem e destino por IATA (por exemplo, GYN e MCZ), ou use as sugestões de cidades brasileiras.
3. Escolha a data e clique em **Buscar preços**.
4. Os resultados mostram os valores recebidos da fonte, companhia, horário de saída e conexões. **Abrir pesquisa no Google Voos** abre a mesma pesquisa para verificar disponibilidade e condições.

A busca pública não grava dados no banco. O horário exibido indica quando o sistema recebeu a página. Resultados podem ser reutilizados em cache por até 5 minutos na mesma instância. Uma nova instância pode consultar novamente.

## Fonte gratuita e limitações

Usamos o projeto aberto [fast-flights](https://github.com/AWeirdDev/flights), versão 3.1.0, para construir as consultas e ler dados incorporados à página pública Google Voos. Os pedidos HTTP usam TLS e não utilizam chaves, integrações pagas ou proxies contratados. O sistema não resolve CAPTCHA nem contorna autenticação: se houver bloqueio ou mudança de formato, informa a falha, sem inventar cotações.

Esta é uma integração **não oficial**, sujeita a bloqueios e alterações. Não possui garantia de disponibilidade. Preços são indicativos, não reservas, e podem mudar. Confira bagagem, taxas, conexões e tarifa final antes de comprar. Quando não houver resultados legíveis, o sistema não afirma que a rota não tem voos.

O pacote foi fixado em versão conhecida para evitar alterações inesperadas no parser. Uma mudança no Google pode exigir atualização. Os resultados da demonstração continuam fictícios e separados da pesquisa pública.

## Rotas salvas e histórico (opcional)

A pesquisa acima funciona sem banco. Para cadastrar rotas, duplicar origens, salvar consultas e visualizar histórico, configure na Vercel:

| Variável | Uso |
|---|---|
| `ADMIN_TOKEN` | Senha administrativa longa e aleatória para seu painel |
| `DATABASE_URL` | Conexão PostgreSQL para guardar rotas e histórico |
| `AIVEN_CA_CERT` | Opcional: certificado CA privado da Aiven em PEM |
| `FLIGHT_PROVIDER` | `google` (padrão; sem chave) |

Faça Redeploy após configurar variáveis. Entre no painel com a senha de `ADMIN_TOKEN`. Se as tabelas estiverem ausentes, clique em **Preparar banco e abrir painel**. A ação é autenticada e cria o esquema de passagens sem apagar dados existentes.

O preparo é para instalação nova e não migra esquemas antigos incompatíveis. Excluir uma rota também exclui seu histórico. Faça backup conforme necessário. Não envie chaves, senhas ou URLs autenticadas no chat ou repositório.

O botão **Consultar preço** das rotas usa a mesma fonte gratuita. Para evitar duração excessiva em Functions, a consulta manual de uma rota aceita intervalo de até três dias. O robô em background pode percorrer até 31 dias. O histórico contém o menor preço retornado na janela, e a data do voo pode mudar entre consultas.

## Robô, sem Telegram

O workflow GitHub Actions roda diariamente às **06:17 de Brasília (09:17 UTC)**, com até quatro rotas por execução. Horários do GitHub podem atrasar. Pode executar manualmente em Actions → Monitor de passagens → Run workflow.

Configure apenas `DATABASE_URL` e, se necessário, `AIVEN_CA_CERT` em **Settings → Secrets and variables → Actions → Secrets**. A configuração da Vercel não é copiada automaticamente ao GitHub.

A fonte padrão é `google`, sem chave. O robô prioriza rotas sem histórico e as com cotação mais antiga. Rotas sem resultado continuam prioritárias; revise-as se impedirem a rotação. Com mais de quatro rotas, nem todas serão consultadas diariamente. `MAX_ROUTES_PER_RUN` pode ser ajustado em Variables. Não aumente a frequência indiscriminadamente: a fonte pública pode bloquear requisições automatizadas.

**Telegram está desativado e não é necessário.** O histórico é salvo sem notificações.

## Banco e segurança

Tabelas: `rotas_monitoradas` e `historico_precos`. Conexões PostgreSQL exigem TLS e são fechadas ao terminar cada operação. Com `AIVEN_CA_CERT`, há validação de certificado e hostname. Sem ele, `sslmode=require` fornece criptografia; uma configuração existente `verify-ca`/`verify-full` é preservada.

A busca pública só consulta uma URL Google fixa com códigos IATA e data validados. Não lê banco nem concede acesso administrativo. Há cache limitado a 64 pesquisas por instância e até duas pesquisas simultâneas por instância; isso não equivale a controle global de tráfego ou proteção completa contra abuso.

## Publicação

Na Vercel, importe a raiz do repositório como **Other**. Não selecione somente `public` e não defina Build Command personalizado. `vercel.json` declara arquivos estáticos e Functions Python. Nenhuma variável é necessária para a busca pública.

Para desenvolvimento local:

```sh
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
python scripts/dev_server.py
# http://localhost:3000
python -m unittest discover -s tests -v
```

## APIs

Públicas:

- `POST /api/pesquisar`: origem, destino e data_voo; preços de ida sem senha ou chave.
- `GET /api/aeroportos?q=...`: sugestões locais brasileiras.
- `GET /api/configuracao`: somente flags de presença de configuração, sem segredos.

Exigem Authorization Bearer com ADMIN_TOKEN:

- `POST /api/configuracao`: verificar/preparar tabelas.
- `GET/POST/PUT/DELETE /api/rotas`: gerenciar rotas.
- `POST /api/consulta`: consultar e gravar preço de rota_id.
- `GET /api/historico`: alimentar gráficos.

## Integrações opcionais legadas

Os módulos SerpApi e Amadeus foram mantidos para compatibilidade, mas **não são necessários nem ativados por padrão**. O workflow usa somente Google gratuito. SerpApi requer chave e cota se selecionada explicitamente; o portal Amadeus Self-Service foi descontinuado segundo seu site atual, e contas antigas dependem de acesso contratado. Não há fallback automático para serviço pago.

## Validação

Testes automatizados cobrem validação de entrada, autenticação administrativa, menor preço por janela, filtros de moeda, falhas sem preços fabricados, cache, sugestões, gravação de histórico e robô sem Telegram. A fonte gratuita foi testada com consulta pública real; sua resposta futura depende da disponibilidade do Google. Testes de banco utilizam conexões simuladas até que o usuário configure PostgreSQL.

A leitura reúne os grupos principais e adicionais da resposta Google, filtra a rota e a data solicitadas, ordena por preço e elimina apenas duplicatas de preço, companhia e itinerário completos. Exibe até 30 opções mais baratas recebidas. O link abre a pesquisa geral com os mesmos filtros; não identifica uma reserva ou opção individual. Alterações do Google e da tarifa ainda podem causar diferenças.
