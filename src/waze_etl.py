import os
import sys
import json
import requests
import psycopg2
import geopandas

from datetime import datetime, timezone
from psycopg2.extras import execute_values
from dotenv import load_dotenv
from shapely.geometry import Point

load_dotenv()

ENDPOINT = "https://www.waze.com/row-partnerhub-api/partners/14420996249/waze-feeds/c5c19146-e0f9-44a7-9815-3862c8a6ed67?format=json&types=alerts,traffic&fa=true"

BAIRRO_TO_ZONE_MAP = {
    # ZONA CENTRAL
    'Centro': 'Zona Central',
    'Cidade Nova': 'Zona Central',
    'Imperial de São Cristóvão': 'Zona Central', # (São Cristóvão)
    'Caju': 'Zona Central',
    'Rio Comprido': 'Zona Central',

    # ZONA SUL
    'Cosme Velho': 'Zona Sul',
    'Gávea': 'Zona Sul',
    'Laranjeiras': 'Zona Sul',
    'Copacabana': 'Zona Sul',
    'Ipanema': 'Zona Sul',
    'Glória': 'Zona Sul',

    # ZONA NORTE
    'Manguinhos': 'Zona Norte',
    'Bonsucesso': 'Zona Norte',
    'Sampaio': 'Zona Norte',
    'Cidade Universitária': 'Zona Norte',
    'Galeão': 'Zona Norte',
    'Barros Filho': 'Zona Norte',
    'Penha Circular': 'Zona Norte',
    'Maracanã': 'Zona Norte',
    'Olaria': 'Zona Norte',
    'Penha': 'Zona Norte',
    'Tijuca': 'Zona Norte',
    'Riachuelo': 'Zona Norte',
    'Parada de Lucas': 'Zona Norte',
    'Pavuna': 'Zona Norte',
    'Irajá': 'Zona Norte',
    'Maré': 'Zona Norte',
    'São Francisco Xavier': 'Zona Norte',
    'Méier': 'Zona Norte',
    'Anchieta': 'Zona Norte',

    # ZONA OESTE
    'Tanque': 'Zona Oeste',
    'Santa Cruz': 'Zona Oeste',
    'Taquara': 'Zona Oeste',
    'Senador Camará': 'Zona Oeste',
    'Santíssimo': 'Zona Oeste',
    'Campo Grande': 'Zona Oeste',
    'Ilha de Guaratiba': 'Zona Oeste',
    'Padre Miguel': 'Zona Oeste',
    'Realengo': 'Zona Oeste',
    'Vargem Grande': 'Zona Oeste',
    'Deodoro': 'Zona Oeste',
    'Jacarepaguá': 'Zona Oeste',
    'Bangu': 'Zona Oeste',
    'Barra Olímpica': 'Zona Oeste',
    'Barra da Tijuca': 'Zona Oeste',
}

GEOJSON_FILE = 'files/Limite_de_Bairros.geojson'

try:
    GDF_BAIRROS = geopandas.read_file(GEOJSON_FILE)

    if GDF_BAIRROS.crs.to_epsg() != 4326:
        GDF_BAIRROS = GDF_BAIRROS.to_crs(epsg=4326)

    print(f"Arquivo GeoJSON '{GEOJSON_FILE}' carregado com sucesso.")

except Exception as e:
    print(f"Não foi possível carregar o arquivo GeoJSON: {e}")
    GDF_BAIRROS = None

def get_pg_conn():
    try:
        conn = psycopg2.connect(
            host=os.getenv( 'PG_HOST', 'localhost' ),
            port=os.getenv( 'PG_PORT', '5432' ),
            dbname=os.getenv( 'PG_DB', 'waze' ),
            user=os.getenv( 'PG_USER', 'postgres' ),
            password=os.getenv( 'PG_PASSWORD', 'postgres' ),
        )
        conn.autocommit = False
        return conn
    except Exception as e:
        print( f' Falha ao connectar no PostgreSQL: {e}' )
        sys.exit( 1 )

def fetch_waze_data():

    try:
        response = requests.get( ENDPOINT )
    except requests.exceptions.RequestException as e:
        print( f' Erro de conexão ao endpoint: {e}' )
        return None, None

    status = response.status_code

    if status != 200:
        print( f'Status code inesperado: {status}' )
        return status, None

    try:
        data = response.json()
    except json.JSONDecodeError as e:
        print( f'JSON inválido: {e}' )
        return status, None

    return status, data

def save_raw(conn, status_code, payload):

    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO waze_raw (http_status, payload)
            VALUES (%s, %s)
            RETURNING id_raw, ingestion_ts;
            """,
            ( status_code, json.dumps(payload) )
        )
        row = cur.fetchone()

    conn.commit()
    print( f'Informação inserida em waze_raw: id_raw={row[0]}, ingestion_ts={row[1]}' )
    return row[0]

def iso_from_millis( millis: int) -> datetime:
    return datetime.fromtimestamp( millis / 1000.0, tz=timezone.utc )

def convert_type( type_original ):

    type_map = {
        'ACCIDENT': 'Acidente',
        'JAM': 'Engarrafamento',
        'HAZARD': 'Perigo na Via',
        'ROAD_CLOSED': 'Via Fechada'
    }

    return type_map.get(type_original, type_original)

def convert_subtype( subtype_original ):

    subtype_map = {
        "HAZARD_ON_ROAD_CAR_STOPPED": "Carro parado na via",
        "HAZARD_ON_ROAD_POT_HOLE": "Buraco na pista",
        "HAZARD_ON_SHOULDER_CAR_STOPPED": "Carro parado no acostamento",
        "HAZARD_ON_ROAD_OBJECT": "Objeto na pista",
        "JAM_HEAVY_TRAFFIC": "Trânsito intenso",
        "ACCIDENT_MAJOR": "Acidente grave",
        "ROAD_CLOSED_EVENT": "Via fechada para evento",
        "HAZARD_ON_ROAD_CONSTRUCTION": "Obra na via",
        "JAM_STAND_STILL_TRAFFIC": "Trânsito parado",
        "HAZARD_ON_ROAD": "Perigo na via",
        "HAZARD_ON_ROAD_TRAFFIC_LIGHT_FAULT": "Semáforo com defeito"
    }

    return subtype_map.get( subtype_original, subtype_original )

def classify_zone( lat, long ):
    if GDF_BAIRROS is None or lat is None or long is None:
        return None, None

    try:
        ponto = Point(long, lat)
        
        for row in GDF_BAIRROS.itertuples():
            if row.geometry.contains(ponto):                

                bairro = getattr(row, 'nome', None)
                zona = BAIRRO_TO_ZONE_MAP.get(bairro, None)
                
                return zona, bairro
                
    except Exception as e:
        print(f"Erro ao classificar zona/bairro para ({lat}, {long}): {e}")

    return None, None

def parse_events( data ):

    events = []

    alerts = data.get( "alerts", [] )

    for a in alerts:
        id_evento = a.get( 'uuid' )

        if not id_evento:
            continue

        pub_millis = a.get( 'pubMillis' )
        if pub_millis is None:
            continue
        ts = iso_from_millis( pub_millis )

        location = a.get( 'location', {} )
        lat = location.get( 'y' )
        long = location.get( 'x' )

        country = a.get( 'country' )
        city = a.get( 'city' )
        street = a.get( 'street' )

        type_original = a.get( 'type' )
        subtype_original = a.get( 'subtype' )

        type_pt = convert_type( type_original ) if type_original else None
        subtype_pt = convert_subtype( subtype_original ) if subtype_original else None

        zona_cidade, bairro = classify_zone( lat, long )

        events.append(
            (
                id_evento, ts, lat, long,
                type_original, subtype_original,
                type_pt, subtype_pt,
                country, city, street, bairro, zona_cidade,
                datetime.now(timezone.utc)
            )
        )

    return events

def upsert_events( conn, rows ):

    if not rows:
        print( f'Nenhum evento para inserir' )
        return

    with conn.cursor() as cur:
        execute_values(
            cur,
            """
            INSERT INTO waze_events_enriched (
                id_evento,
                timestamp_evento_iso,
                latitude,
                longitude,
                type_original,
                subtype_original,
                type_pt,
                subtype_pt,
                country,
                city,
                street,
                bairro,
                zona_cidade,
                timestamp_ingestao
            )
            VALUES %s
            ON CONFLICT (id_evento) DO UPDATE SET
                timestamp_evento_iso = EXCLUDED.timestamp_evento_iso,
                latitude = EXCLUDED.latitude,
                longitude = EXCLUDED.longitude,
                type_original = EXCLUDED.type_original,
                subtype_original = EXCLUDED.subtype_original,
                type_pt = EXCLUDED.type_pt,
                subtype_pt = EXCLUDED.subtype_pt,
                country = EXCLUDED.country,
                city = EXCLUDED.city,
                street = EXCLUDED.street,
                bairro = EXCLUDED.bairro,
                zona_cidade = EXCLUDED.zona_cidade, 
                timestamp_ingestao = EXCLUDED.timestamp_ingestao;
            """,
            rows
        )
    conn.commit()
    print( f'Dados inseridos/atualizados {len(rows)} eventos em waze_events_enriched' )


def main():

    conn = get_pg_conn()

    status, data = fetch_waze_data()
    if data is None:
        print( 'Não há dados' )
        conn.close()
        return

    save_raw( conn, status, data )

    events = parse_events( data )
    upsert_events( conn, events )

    conn.close()


if __name__ == "__main__":
    main()
