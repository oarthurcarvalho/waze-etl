# Projeto ETL Waze - Desafio de Engenharia de Dados

Este projeto é um pipeline de ETL desenvolvido em Python como solução para um desafio técnico. O script consome dados em tempo real da API de alertas do Waze, enriquece esses dados com informações geoespaciais e os armazena em um banco de dados PostgreSQL.

## Funcionalidades

* **Extração:** Coleta de dados de alertas e tráfego da API do Waze (endpoint partnerhub).
* **Staging:** Armazena o JSON bruto (`payload`) em uma tabela `waze_raw`, permitindo **auditoria** e **reprocessamento**.
* **Transformação:**
    * Converte timestamps (`pubMillis`) para o formato ISO 8601 com timezone.
    * Traduz tipos e subtipos de alertas para português.
* **Enriquecimento:**
    * Utiliza um arquivo GeoJSON e a biblioteca `geopandas` para identificar o **bairro** e a **zona da cidade** (ex: "Zona Sul") de cada evento com base em sua latitude e longitude.
* **Carregamento (Load):** Insere os dados tratados na tabela `waze_events_enriched` usando um comando `UPSERT` (`ON CONFLICT DO UPDATE`) para garantir a integridade dos dados e evitar duplicatas.

## Estrutura do Projeto

```
/
├── .env.example           # Exemplo de arquivo de variáveis de ambiente
├── .gitignore             # Arquivos ignorados pelo Git
├── README.md              # Este arquivo
├── requirements.txt       # Dependências do Python
├── data/
│   └── limite_bairros.geojson  # Arquivo GeoJSON para enriquecimento (Bairros do Rio)
├── sql/
│   └── create_tables.sql  # Script SQL para criar as tabelas no PostgreSQL
└── src/
    └── waze_etl.py        # O script principal do ETL
```

## Como Rodar o Projeto

### Pré-requisitos

* Python 3.13
* PostgreSQL com a extensão **PostGIS** (recomendado para o `create_tables.sql` funcionar, embora o script Python não use PostGIS diretamente).
* Git

### 1. Clonar o Repositório

```bash
git clone https://[SEU-LINK-DO-GITHUB]/projeto-waze-etl.git
cd projeto-waze-etl
```

### 2. Configurar o Ambiente Virtual

Recomenda-se usar um ambiente virtual para isolar as dependências.

```bash
# Criar o ambiente virtual
python -m venv .venv

# Ativar (macOS/Linux)
source .venv/bin/activate

# Ativar (Windows)
.\.venv\Scripts\activate
```

### 3. Instalar Dependências

```bash
pip install -r requirements.txt
```

### 4. Configurar o Banco de Dados

1.  Certifique-se de que seu servidor PostgreSQL esteja rodando.
2.  Crie um banco de dados (ex: `waze`).
3.  Execute o script SQL para criar as tabelas:
    ```bash
    psql -h localhost -U postgres -d waze -f sql/create_tables.sql
    ```

### 5. Configurar Variáveis de Ambiente

Copie o arquivo de exemplo e preencha com suas credenciais do PostgreSQL.

```bash
cp .env.example .env
```

Agora, edite o arquivo `.env` com seu editor de texto preferido.

### 6. Executar o ETL

Basta rodar o script Python.

```bash
python src/waze_etl.py
```

### 7. Verificar os Dados

Você pode verificar os resultados diretamente no seu banco:

```sql
-- Verificar a tabela raw
SELECT http_status, ingestion_ts FROM waze_raw ORDER BY ingestion_ts DESC LIMIT 10;

-- Verificar os dados enriquecidos
SELECT city, bairro, zona_cidade, type_pt FROM waze_events_enriched WHERE bairro IS NOT NULL LIMIT 10;
```
