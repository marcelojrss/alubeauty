PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS admins (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nome TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    senha_hash TEXT NOT NULL,
    criado_em TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS servicos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nome TEXT NOT NULL,
    descricao TEXT NOT NULL,
    duracao_min INTEGER NOT NULL CHECK (duracao_min > 0),
    preco REAL NOT NULL CHECK (preco >= 0),
    icone TEXT NOT NULL DEFAULT 'sparkles',
    ativo INTEGER NOT NULL DEFAULT 1,
    destaque INTEGER NOT NULL DEFAULT 1,
    criado_em TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS clientes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nome TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    telefone TEXT NOT NULL,
    observacoes TEXT NOT NULL DEFAULT '',
    criado_em TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS horarios_funcionamento (
    dia_semana INTEGER PRIMARY KEY CHECK (dia_semana BETWEEN 0 AND 6),
    aberto INTEGER NOT NULL DEFAULT 1,
    hora_abertura TEXT NOT NULL DEFAULT '09:00',
    hora_fechamento TEXT NOT NULL DEFAULT '18:00',
    intervalo_inicio TEXT DEFAULT '12:00',
    intervalo_fim TEXT DEFAULT '13:00'
);

CREATE TABLE IF NOT EXISTS bloqueios_agenda (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    data TEXT NOT NULL,
    hora_inicio TEXT,
    hora_fim TEXT,
    dia_inteiro INTEGER NOT NULL DEFAULT 0,
    motivo TEXT NOT NULL DEFAULT 'Indisponível',
    criado_em TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS agendamentos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    cliente_id INTEGER NOT NULL,
    servico_id INTEGER NOT NULL,
    data TEXT NOT NULL,
    hora_inicio TEXT NOT NULL,
    hora_fim TEXT NOT NULL,
    preco_no_agendamento REAL NOT NULL,
    status TEXT NOT NULL DEFAULT 'pendente'
        CHECK (status IN ('pendente', 'confirmado', 'concluido', 'cancelado', 'faltou')),
    observacoes TEXT NOT NULL DEFAULT '',
    token_publico TEXT NOT NULL UNIQUE,
    lembrete_enviado INTEGER NOT NULL DEFAULT 0,
    avaliacao_enviada INTEGER NOT NULL DEFAULT 0,
    criado_em TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    FOREIGN KEY (cliente_id) REFERENCES clientes(id),
    FOREIGN KEY (servico_id) REFERENCES servicos(id)
);

CREATE INDEX IF NOT EXISTS idx_agendamentos_data_status
    ON agendamentos (data, status);

CREATE TABLE IF NOT EXISTS depoimentos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    agendamento_id INTEGER UNIQUE,
    cliente_nome TEXT NOT NULL,
    tempo_cliente TEXT NOT NULL DEFAULT 'Cliente verificada',
    nota INTEGER CHECK (nota BETWEEN 1 AND 5),
    comentario TEXT NOT NULL DEFAULT '',
    token_avaliacao TEXT UNIQUE,
    respondido INTEGER NOT NULL DEFAULT 0,
    aprovado INTEGER NOT NULL DEFAULT 0,
    criado_em TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    FOREIGN KEY (agendamento_id) REFERENCES agendamentos(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS email_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    destinatario TEXT NOT NULL,
    assunto TEXT NOT NULL,
    tipo TEXT NOT NULL,
    provedor TEXT NOT NULL,
    status TEXT NOT NULL,
    erro TEXT DEFAULT '',
    enviado_em TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);
