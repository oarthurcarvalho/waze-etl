CREATE TABLE IF NOT EXISTS waze_raw (
	id_raw BIGSERIAL PRIMARY KEY,
	ingestion_ts TIMESTAMPTZ NOT NULL DEFAULT NOW(),
	http_status INT NOT NULL,
	payload JSONB NOT NULL
);


CREATE TABLE IF NOT EXISTS waze_events_enriched (
	id_evento TEXT PRIMARY KEY,
	timestamp_evento_iso TIMESTAMPTZ,
	latitude FLOAT8,
	longitude FLOAT8,
	type_original TEXT,
	subtype_original TEXT,
	type_pt TEXT,
	subtype_pt TEXT,
	country TEXT,
	city TEXT,
	street TEXT,
	bairro TEXT,
	zona_cidade TEXT,
	timestamp_ingestao TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
