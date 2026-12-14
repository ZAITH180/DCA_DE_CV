import os
import sqlite3

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
INSTANCE_DIR = os.path.join(BASE_DIR, "instance")
os.makedirs(INSTANCE_DIR, exist_ok=True)
DB_PATH = os.path.join(INSTANCE_DIR, "database.db")

if os.path.exists(DB_PATH):
    os.remove(DB_PATH)

conn = sqlite3.connect(DB_PATH)
cur = conn.cursor()
cur.execute("PRAGMA foreign_keys = ON;")

cur.executescript("""
CREATE TABLE usuarios (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username VARCHAR(80) NOT NULL,
    email VARCHAR(120) NOT NULL UNIQUE,
    password VARCHAR(255) NOT NULL,
    rol VARCHAR(80) NOT NULL DEFAULT 'usuario',
    ultima_revision DATETIME DEFAULT NULL
);

CREATE TABLE denuncias (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    usuario_id INTEGER DEFAULT NULL,
    token VARCHAR(32) DEFAULT NULL UNIQUE,
    categoria VARCHAR(100) NOT NULL,
    descripcion TEXT NOT NULL,
    ruta_imagen VARCHAR(255) DEFAULT NULL,
    latitud VARCHAR(50) DEFAULT NULL,
    longitud VARCHAR(50) DEFAULT NULL,
    fecha TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    estado VARCHAR(50) DEFAULT 'Reciente',
    departamento VARCHAR(100) DEFAULT NULL,
    comentario_admin TEXT DEFAULT NULL,
    motivo_rechazo VARCHAR(120) DEFAULT NULL,
    comentario_rechazo TEXT DEFAULT NULL,
    area_municipal VARCHAR(120) DEFAULT NULL,
    derivada_a VARCHAR(120) DEFAULT NULL,
    fecha_derivacion DATETIME DEFAULT NULL,
    FOREIGN KEY (usuario_id) REFERENCES usuarios(id) ON DELETE SET NULL
);

CREATE TABLE seguimiento_denuncias (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    denuncia_id INTEGER NOT NULL,
    admin_id INTEGER DEFAULT NULL,
    accion VARCHAR(50) NOT NULL,
    departamento VARCHAR(100) DEFAULT NULL,
    motivo VARCHAR(120) DEFAULT NULL,
    comentario TEXT DEFAULT NULL,
    estado_resultante VARCHAR(50) DEFAULT NULL,
    fecha TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (denuncia_id) REFERENCES denuncias(id) ON DELETE CASCADE,
    FOREIGN KEY (admin_id) REFERENCES usuarios(id) ON DELETE SET NULL
);
""")

usuarios = [
    (2, 'Josue Garcia', 'jsuegca21@gmail.com', 'pbkdf2:sha256:1000000$eB1l3V6ULKtZKIW5$f71efc12a03d0f2475bff8be30a5ee44552d8314a81bc6db253f62c3736927cd', 'usuario', None),
    (3, 'Josue ', 'josue32lop3z@gmail.com', 'pbkdf2:sha256:1000000$X3znRWf8Uzw7HrAe$995ea90bbcacca594215aa80e900341218aa8b7c36e6de0a6d010d0079f536b3', 'usuario', None),
    (4, 'Administrador D.C.A', 'admin@dcadesv.com', 'pbkdf2:sha256:1000000$jeGN3ZSv0J9vCaOg$7f869062582fd124aa0ddb45848a6e55059fa7286b48e8be20ee655fe8298242', 'admin', '2026-12-13 21:12:05'),
    (6, 'Rosa', 'rosa3@gmail.com', 'pbkdf2:sha256:1000000$1NpxfhkU3zVMeIme$28fe0fefbb970dc7eb56269cde16359a6b992329b2edeb779cdd9950db66b2f9', 'usuario', None),
    (7, 'josue ', 'josue3@gmail.com', 'pbkdf2:sha256:1000000$58rR3VSf5ynTgkIE$bde306d6bba0986ab0d3f721f4c814977477642ef565502b008ce2124010fdab', 'usuario', None),
    (8, 'AES', 'aes@dcadesv.com', 'pbkdf2:sha256:1000000$ZSPjAJbSJsVtIFjw$e3323f345b5a406fab8094b9d002c221155fccebe26673dbc7e972291e36170c', 'Admin AES', None),
    (9, 'victor', 'victor5@gmail.com', 'pbkdf2:sha256:1000000$2LDDSZwnO7oz2O51$bc09563e62210f52a3f1cb2593fb36d5a8d5c70e5c79c6b23636bf58060a7db7', 'usuario', None),
]

denuncias = [
    (6, None, None, 'Vandalismo', 'yioreijrofdjdj', 'istockphoto-174662203-612x612.jpg', '13.341505881274127', '-88.4186834278262', '2026-11-06 16:18:30', 'Reciente', None, None, None, None, None, None, None),
    (7, None, 'F845F746', 'Vandalismo', 'ddddd', None, '13.292347', '-88.552831', '2026-12-08 04:24:28', 'Reciente', None, None, None, None, None, None, None),
    (8, None, '9B664C96', 'Otro', 'tyyyyyyy', None, '', '', '2026-12-08 04:31:45', 'En Proceso', None, 'ddddddddddd', None, None, None, 'AES', None),
    (9, None, '63FB6DC3', 'Acoso', 'mmmmmmmmmmmmmmm', None, '13.292347', '-88.552831', '2026-12-08 04:42:37', 'Reciente', None, None, None, None, None, None, None),
    (10, 2, None, 'Vandalismo', 'jjjjjjjjjjjjj', 'camara.png', '13.292347', '-88.552831', '2026-12-08 05:03:32', 'Reciente', None, None, None, None, None, None, None),
    (11, 3, None, 'Acoso', 'hhhh', 'istockphoto-174662203-612x612.jpg', '13.292347', '-88.552831', '2026-12-08 06:40:40', 'En Proceso', 'AES', 'jfiehfdufchbdejhdbuqwdhudhbcuedbueueu', None, None, None, None, None),
]

seguimientos = [
    (1, 11, 4, 'envio_departamento', 'AES', None, None, 'En Proceso', '2026-12-11 21:38:08'),
    (2, 11, 4, 'cambio_estado', None, None, None, 'En Proceso', '2026-12-11 21:38:25'),
    (3, 11, 4, 'cambio_estado', None, None, 'Estado actualizado a En Proceso', 'En Proceso', '2026-12-11 23:33:34'),
    (4, 8, 4, 'derivacion_empresa', 'AES', None, 'Denuncia enviada a AES', 'En Proceso', '2026-12-11 23:33:48'),
    (5, 11, 8, 'cambio_estado', None, None, 'Estado actualizado a En Proceso', 'En Proceso', '2026-12-11 23:34:49'),
    (6, 8, 8, 'seguimiento_empresa', 'AES', None, 'ddddddddddd', 'En Proceso', '2026-12-11 23:40:31'),
    (7, 8, 8, 'seguimiento_empresa', 'AES', None, 'ddddddddddd', 'Cerrada', '2026-12-11 23:40:34'),
    (8, 11, 8, 'seguimiento_empresa', 'Admin AES', None, 's', 'En Proceso', '2026-12-11 23:41:24'),
    (9, 11, 8, 'seguimiento_empresa', 'Admin AES', None, 'jfiehfdufchbdejhdbuqwdhudhbcuedbueueu', 'Cerrada', '2026-12-11 23:43:42'),
    (10, 11, 8, 'cambio_estado', 'AES', None, 'Estado actualizado a En Proceso', 'En Proceso', '2026-12-11 23:53:57'),
    (11, 8, 8, 'cambio_estado', 'AES', None, 'Estado actualizado a En Proceso', 'En Proceso', '2026-12-11 23:54:29'),
]

cur.executemany(
    "INSERT INTO usuarios (id, username, email, password, rol, ultima_revision) VALUES (?, ?, ?, ?, ?, ?)",
    usuarios,
)
cur.executemany(
    """INSERT INTO denuncias (
        id, usuario_id, token, categoria, descripcion, ruta_imagen,
        latitud, longitud, fecha, estado, departamento, comentario_admin,
        motivo_rechazo, comentario_rechazo, area_municipal, derivada_a, fecha_derivacion
    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
    denuncias,
)
cur.executemany(
    """INSERT INTO seguimiento_denuncias (
        id, denuncia_id, admin_id, accion, departamento, motivo,
        comentario, estado_resultante, fecha
    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
    seguimientos,
)

conn.commit()
conn.close()
print("Base SQLite creada correctamente en:", DB_PATH)