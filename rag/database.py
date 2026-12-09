"""Catálogo SQLite; solo las revisiones confirmadas son consultables."""
import sqlite3
from . import config


def connect():
	config.DATA.mkdir(parents=True, exist_ok=True)
	db = sqlite3.connect(config.DB)
	db.row_factory = sqlite3.Row
	db.execute('PRAGMA foreign_keys=ON')
	db.executescript('''
	CREATE TABLE IF NOT EXISTS novela(id TEXT PRIMARY KEY, nombre TEXT NOT NULL, carpeta TEXT NOT NULL, idioma TEXT NOT NULL);
	CREATE TABLE IF NOT EXISTS archivo(id TEXT PRIMARY KEY, novela_id TEXT NOT NULL REFERENCES novela(id), ruta TEXT NOT NULL,
	 hash TEXT NOT NULL, config_hash TEXT NOT NULL, revision TEXT NOT NULL UNIQUE, modelo_digest TEXT NOT NULL,
	 fragmentos INTEGER NOT NULL, actualizado TEXT DEFAULT CURRENT_TIMESTAMP, UNIQUE(novela_id,ruta));
	CREATE TABLE IF NOT EXISTS volumen(novela_id TEXT REFERENCES novela(id), numero INTEGER, PRIMARY KEY(novela_id,numero));
	CREATE TABLE IF NOT EXISTS capitulo(archivo_id TEXT REFERENCES archivo(id) ON DELETE CASCADE, seccion INTEGER, numero INTEGER, volumen INTEGER, global_num INTEGER, titulo TEXT,
	 PRIMARY KEY(archivo_id,seccion));
	CREATE TABLE IF NOT EXISTS historial(id INTEGER PRIMARY KEY, novela_id TEXT, ruta TEXT, accion TEXT, detalle TEXT, fecha TEXT DEFAULT CURRENT_TIMESTAMP);
	''')
	return db
