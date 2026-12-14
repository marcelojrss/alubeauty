import os
import sqlite3
from pathlib import Path
from werkzeug.security import generate_password_hash
from backend.config import Config

SCHEMA_PATH = Path(__file__).resolve().parent / "schema.sql"


def get_connection(db_path: str | None = None) -> sqlite3.Connection:
    path = db_path or Config.DATABASE_PATH
    os.makedirs(os.path.dirname(path), exist_ok=True)
    conn = sqlite3.connect(path, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db(db_path: str | None = None) -> None:
    conn = get_connection(db_path)
    try:
        with open(SCHEMA_PATH, "r", encoding="utf-8") as f:
            conn.executescript(f.read())

        _seed_admin(conn)
        _seed_horarios(conn)
        _seed_servicos(conn)
        _seed_depoimentos(conn)
        conn.commit()
    finally:
        conn.close()


def _seed_admin(conn: sqlite3.Connection) -> None:
    count = conn.execute("SELECT COUNT(*) FROM admins").fetchone()[0]
    if count == 0:
        senha_hash = generate_password_hash(Config.ADMIN_DEFAULT_PASSWORD)
        conn.execute(
            "INSERT INTO admins (nome, email, senha_hash) VALUES (?, ?, ?)",
            (Config.ADMIN_DEFAULT_NAME, Config.ADMIN_DEFAULT_EMAIL, senha_hash),
        )


def _seed_horarios(conn: sqlite3.Connection) -> None:
    count = conn.execute("SELECT COUNT(*) FROM horarios_funcionamento").fetchone()[0]
    if count == 0:
        # 0 = Segunda ... 5 = Sábado, 6 = Domingo
        padrao = [
            (0, 1, "09:00", "18:00", "12:00", "13:00"),
            (1, 1, "09:00", "18:00", "12:00", "13:00"),
            (2, 1, "09:00", "18:00", "12:00", "13:00"),
            (3, 1, "09:00", "18:00", "12:00", "13:00"),
            (4, 1, "09:00", "18:00", "12:00", "13:00"),
            (5, 1, "09:00", "14:00", None, None),
            (6, 0, "09:00", "12:00", None, None),
        ]
        conn.executemany(
            """
            INSERT INTO horarios_funcionamento
                (dia_semana, aberto, hora_abertura, hora_fechamento, intervalo_inicio, intervalo_fim)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            padrao,
        )


def _seed_servicos(conn: sqlite3.Connection) -> None:
    count = conn.execute("SELECT COUNT(*) FROM servicos").fetchone()[0]
    if count == 0:
        iniciais = [
            (
                "Design de Sobrancelhas",
                "Mapeamento facial e visagismo para encontrar o formato perfeito para seu rosto, com ou sem henna.",
                30,
                60.00,
                "eye",
                1,
                1,
            ),
            (
                "Limpeza de Pele Profunda",
                "Remoção de cravos e impurezas com extração confortável e hidratação inclusa para devolver o viço da pele.",
                90,
                150.00,
                "droplet",
                1,
                1,
            ),
            (
                "Drenagem Linfática",
                "Massagem suave especializada para eliminar retenção de líquidos, reduzir inchaço e melhorar a circulação.",
                50,
                130.00,
                "activity",
                1,
                1,
            ),
            (
                "Depilação",
                "Métodos com cera morna hipoalergênica ou linha egípcia para uma pele lisa, macia e com acabamento perfeito.",
                45,
                80.00,
                "feather",
                1,
                0,
            ),
            (
                "Massagem Relaxante",
                "Alívio de tensões musculares e estresse com óleos essenciais e aromaterapia em ambiente climatizado.",
                60,
                120.00,
                "sun",
                1,
                0,
            ),
            (
                "Corporal & Celulite",
                "Protocolos modeladores com produtos ativos para gordura localizada, flacidez e celulite.",
                60,
                140.00,
                "zap",
                1,
                0,
            ),
            (
                "Peeling Químico",
                "Renovação celular intensa indicada para uniformização, clareamento de manchas e marcas de acne.",
                45,
                160.00,
                "layers",
                1,
                0,
            ),
            (
                "Micropigmentação",
                "Sobrancelhas e lábios definidos com efeito realista, natural e de alta durabilidade.",
                120,
                350.00,
                "pen-tool",
                1,
                0,
            ),
        ]
        conn.executemany(
            """
            INSERT INTO servicos (nome, descricao, duracao_min, preco, icone, ativo, destaque)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            iniciais,
        )


def _seed_depoimentos(conn: sqlite3.Connection) -> None:
    count = conn.execute("SELECT COUNT(*) FROM depoimentos").fetchone()[0]
    if count == 0:
        iniciais = [
            (
                "Camila Silva",
                "Cliente há 7 meses",
                5,
                "Excelente profissional. Muito simpática e ótimas técnicas. Já recomendei para todas as amigas.",
                1,
                1,
            ),
            (
                "Ana Beatriz",
                "Cliente há 1 mês",
                5,
                "Profissional incrível e resultados visíveis já na primeira sessão!",
                1,
                1,
            ),
            (
                "Juliana Santos",
                "Cliente há 5 meses",
                5,
                "O ambiente é tão relaxante que já considero minhas visitas à Alu Beauty como meu momento de autocuidado.",
                1,
                1,
            ),
        ]
        conn.executemany(
            """
            INSERT INTO depoimentos (cliente_nome, tempo_cliente, nota, comentario, respondido, aprovado)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            iniciais,
        )
