# Alu Beauty — Estética & Bem-Estar ✨

Aplicação web full-stack para a clínica **Alu Beauty**, unindo um site institucional responsivo a um sistema completo de **agendamento online inteligente**, **notificações por e-mail** e **painel administrativo (backoffice)** isolado.

> Front-end em **HTML5 + TailwindCSS + Web Components** integrado a uma **API REST em Python (Flask + SQLite)**.

---

## ✨ Funcionalidades

### Site Público (Clientes)
- **Home dinâmica (`/`):** Hero institucional, serviços em destaque carregados do banco de dados e depoimentos reais moderados.
- **Catálogo de Serviços (`/pages/servicos.html`):** Listagem dinâmica via API com busca por termo, ordenação (preço/duração), diferenciais da clínica, jornada de atendimento e FAQ.
- **Agendamento Inteligente (`/pages/agendamento.html`):**
  - Layout *split-screen* com resumo da reserva em tempo real.
  - Cálculo automático de horários livres cruzando **duração do procedimento**, **expediente semanal**, **intervalo de almoço**, **bloqueios manuais** e **agendamentos já existentes**.
  - Proteção contra conflito de horários simultâneos via transação exclusiva no SQLite (`BEGIN IMMEDIATE`).
- **Autoatendimento sem login (`/pages/gerenciar-agendamento.html`):** Link com token único enviado por e-mail para a cliente confirmar presença ou cancelar (liberando o horário automaticamente).
- **Avaliação Pós-Atendimento (`/pages/avaliar.html`):** Convite automático enviado por e-mail quando o atendimento é concluído.

### Painel Administrativo (`/admin`)
- **Acesso isolado da vitrine pública:** Autenticação via **JWT** com senhas criptografadas (`werkzeug.security`) em `/admin/login`.
- **Dashboard Financeiro e Operacional:** Faturamento concluído vs. previsto por mês, total de agendamentos, taxa de cancelamento/faltas e ranking de serviços mais procurados.
- **Gestão de Agenda:** Filtros rápidos (*Hoje*, *Esta Semana*, *Este Mês*, intervalo personalizado, status e busca) e **modal de confirmação antes de trocar status**, com opção de escolher se a cliente deve ou não ser notificada por e-mail.
- **CRUD Completo de Serviços:** Criar, editar, ativar/desativar, definir ícones/destaques na Home e remover procedimentos preservando histórico.
- **Horários e Bloqueios:** Edição do expediente semanal (incluindo almoço) e cadastro de folgas, feriados ou bloqueios parciais.
- **Mini-CRM de Clientes:** Ficha automática vinculada ao e-mail, histórico completo de procedimentos e campo de anotações internas (alergias, tipo de pele, preferências).
- **Moderação de Depoimentos e Log de E-mails:** Aprovação/ocultação de avaliações antes de irem para a Home e auditoria dos e-mails disparados.

### Automações
- **Notificações por E-mail (3 modos):** Suporte a `console` (desenvolvimento), `smtp` (Gmail/Brevo) e `resend` (API HTTP).
- **Lembretes Automáticos (24h):** Rotina em segundo plano com **APScheduler** que verifica agendamentos das próximas 24 horas e envia lembretes para reduzir faltas (*no-show*).

---

## 🧱 Tecnologias Utilizadas

| Camada | Tecnologias |
| :--- | :--- |
| **Front-end** | HTML5, CSS3, TailwindCSS (CDN), JavaScript (Vanilla JS + Web Components), Feather Icons, Google Fonts (Poppins) |
| **Back-end** | Python 3, Flask, Flask-CORS, PyJWT, Werkzeug, APScheduler, python-dotenv, Requests, Gunicorn |
| **Banco de Dados** | SQLite (schema relacional de 8 tabelas com restrições `CHECK`, chaves estrangeiras ativas e *seed* automático) |
| **Containerização** | Docker (`Dockerfile` pronto para build com Gunicorn) |

---

## 📁 Estrutura do Projeto

```text
.
├── index.html                           # Página inicial (serviços em destaque e depoimentos via API)
├── script.js                            # Animações de scroll e consumo da API na Home
├── requirements.txt                     # Dependências Python
├── .env.example                         # Modelo de variáveis de ambiente
├── .gitignore
├── Dockerfile                           # Empacotamento opcional com Docker + Gunicorn
├── assets/
│   ├── css/style.css
│   └── img/
├── components/
│   ├── navbar.js                        # Web Component da barra de navegação pública
│   └── footer.js                        # Web Component do rodapé público
├── pages/
│   ├── servicos.html                    # Catálogo dinâmico + FAQ
│   ├── sobre.html                       # História e qualificações
│   ├── agendamento.html                 # Agendamento online com horários em tempo real
│   ├── gerenciar-agendamento.html       # Confirmação/cancelamento via token único
│   ├── avaliar.html                     # Envio de depoimento pós-atendimento
│   ├── login.html                       # Tela de login do backoffice (/admin/login)
│   └── admin.html                       # Painel administrativo (/admin)
└── backend/
    ├── app.py                           # Ponto de entrada Flask (API + rotas limpas + arquivos estáticos)
    ├── auth.py                          # Geração/validação JWT e decorator @admin_required
    ├── config.py                        # Leitura das variáveis do .env
    ├── database.py                      # Conexão SQLite, criação de tabelas e seed automático
    ├── schema.sql                       # Modelagem relacional (8 tabelas com CHECKs e índices)
    ├── routes/
    │   ├── public_routes.py             # Endpoints públicos (/api/...)
    │   └── admin_routes.py              # Endpoints administrativos (/api/admin/...)
    └── services/
        ├── availability.py              # Motor de cálculo de horários livres e prevenção de conflitos
        ├── email_service.py             # Templates HTML e disparo via Console, SMTP ou Resend
        └── scheduler.py                 # Job de lembretes automáticos (24h)
```

---

## 🗄️ Modelagem de Dados (Diagrama ER)

O banco relacional (`backend/schema.sql`) é composto por **8 entidades** com `PRAGMA foreign_keys = ON` ativo em todas as conexões, índice composto em `agendamentos(data, status)` para acelerar a consulta de disponibilidade e *snapshot* de preço (`preco_no_agendamento`) para preservar o histórico financeiro do Dashboard.

```mermaid
erDiagram
    clientes {
        INTEGER id PK "AUTOINCREMENT"
        TEXT nome "NOT NULL"
        TEXT email UK "NOT NULL (chave natural CRM)"
        TEXT telefone "NOT NULL"
        TEXT observacoes "NOT NULL | DEFAULT ''"
        TEXT criado_em "NOT NULL | DEFAULT localtime"
    }

    servicos {
        INTEGER id PK "AUTOINCREMENT"
        TEXT nome "NOT NULL"
        TEXT descricao "NOT NULL"
        INTEGER duracao_min "NOT NULL | CHECK (> 0)"
        REAL preco "NOT NULL | CHECK (>= 0)"
        TEXT icone "NOT NULL | DEFAULT 'sparkles'"
        INTEGER ativo "NOT NULL | DEFAULT 1 | CHECK IN (0, 1)"
        INTEGER destaque "NOT NULL | DEFAULT 1 | CHECK IN (0, 1)"
        TEXT criado_em "NOT NULL | DEFAULT localtime"
    }

    agendamentos {
        INTEGER id PK "AUTOINCREMENT"
        INTEGER cliente_id FK "NOT NULL -> clientes.id"
        INTEGER servico_id FK "NOT NULL -> servicos.id"
        TEXT data "NOT NULL | IDX (data, status)"
        TEXT hora_inicio "NOT NULL (HH:MM)"
        TEXT hora_fim "NOT NULL | CHECK (hora_fim > hora_inicio)"
        REAL preco_no_agendamento "NOT NULL | CHECK (>= 0) | snapshot"
        TEXT status "NOT NULL | IDX | CHECK IN ('pendente', 'confirmado', 'concluido', 'cancelado', 'faltou')"
        TEXT observacoes "NOT NULL | DEFAULT ''"
        TEXT token_publico UK "NOT NULL (acesso sem login)"
        INTEGER lembrete_enviado "NOT NULL | DEFAULT 0 | CHECK IN (0, 1)"
        INTEGER avaliacao_enviada "NOT NULL | DEFAULT 0 | CHECK IN (0, 1)"
        TEXT criado_em "NOT NULL | DEFAULT localtime"
    }

    depoimentos {
        INTEGER id PK "AUTOINCREMENT"
        INTEGER agendamento_id FK,UK "NULL | ON DELETE SET NULL"
        TEXT cliente_nome "NOT NULL"
        TEXT tempo_cliente "NOT NULL | DEFAULT 'Cliente verificada'"
        INTEGER nota "CHECK (IS NULL OR BETWEEN 1 AND 5)"
        TEXT comentario "NOT NULL | DEFAULT ''"
        TEXT token_avaliacao UK "NULL (link de avaliacao)"
        INTEGER respondido "NOT NULL | DEFAULT 0 | CHECK IN (0, 1)"
        INTEGER aprovado "NOT NULL | DEFAULT 0 | CHECK IN (0, 1) e exige respondido = 1"
        TEXT criado_em "NOT NULL | DEFAULT localtime"
    }

    horarios_funcionamento {
        INTEGER dia_semana PK "CHECK (0=Seg .. 6=Dom)"
        INTEGER aberto "NOT NULL | DEFAULT 1 | CHECK IN (0, 1)"
        TEXT hora_abertura "NOT NULL | DEFAULT '09:00'"
        TEXT hora_fechamento "NOT NULL | CHECK (aberto = 0 OR > hora_abertura)"
        TEXT intervalo_inicio "NULL ou >= hora_abertura"
        TEXT intervalo_fim "NULL ou (> intervalo_inicio e <= hora_fechamento)"
    }

    bloqueios_agenda {
        INTEGER id PK "AUTOINCREMENT"
        TEXT data "NOT NULL (YYYY-MM-DD)"
        TEXT hora_inicio "NULL se dia_inteiro = 1 | NOT NULL se 0"
        TEXT hora_fim "NULL se dia_inteiro = 1 | > hora_inicio se 0"
        INTEGER dia_inteiro "NOT NULL | DEFAULT 0 | CHECK IN (0, 1)"
        TEXT motivo "NOT NULL | DEFAULT 'Indisponivel'"
        TEXT criado_em "NOT NULL | DEFAULT localtime"
    }

    admins {
        INTEGER id PK "AUTOINCREMENT"
        TEXT nome "NOT NULL"
        TEXT email UK "NOT NULL"
        TEXT senha_hash "NOT NULL | CHECK (length >= 20 | hash Werkzeug)"
        TEXT criado_em "NOT NULL | DEFAULT localtime"
    }

    email_logs {
        INTEGER id PK "AUTOINCREMENT"
        TEXT destinatario "NOT NULL"
        TEXT assunto "NOT NULL"
        TEXT tipo "NOT NULL"
        TEXT provedor "NOT NULL | CHECK IN ('console', 'smtp', 'resend')"
        TEXT status "NOT NULL | CHECK IN ('enviado', 'erro')"
        TEXT erro "DEFAULT ''"
        TEXT enviado_em "NOT NULL | DEFAULT localtime"
    }

    clientes ||--o{ agendamentos : "realiza (1 : 0..N)"
    servicos ||--o{ agendamentos : "possui (1 : 0..N)"
    agendamentos |o--o| depoimentos : "gera (0..1 : 0..1)"
```

### Principais Restrições de Integridade (`CHECK`)

| Tabela | Regra garantida no banco |
| :--- | :--- |
| **`horarios_funcionamento`** | `aberto = 0 OR hora_fechamento > hora_abertura`; intervalo de almoço totalmente `NULL` ou contido entre abertura e fechamento com `intervalo_fim > intervalo_inicio`. |
| **`bloqueios_agenda`** | `dia_inteiro = 1` exige `hora_inicio` e `hora_fim` nulos; `dia_inteiro = 0` exige ambos preenchidos com `hora_fim > hora_inicio`. |
| **`agendamentos`** | `hora_fim > hora_inicio`, `preco_no_agendamento >= 0` e `status IN ('pendente', 'confirmado', 'concluido', 'cancelado', 'faltou')`. |
| **`depoimentos`** | `aprovado = 0 OR respondido = 1` (impede aprovar um convite ainda não respondido) e `agendamento_id` único com `ON DELETE SET NULL`. |
| **`admins` / `email_logs`** | `length(senha_hash) >= 20` (evita senha em texto puro curto); `provedor IN ('console', 'smtp', 'resend')` e `status IN ('enviado', 'erro')`. |

---

## 🔌 Principais Endpoints da API

### Rotas Públicas
| Método | Rota | Descrição |
| :--- | :--- | :--- |
| `GET` | `/api/health` | Verifica status da API |
| `GET` | `/api/servicos` | Lista serviços ativos (`?destaque=1` para a Home) |
| `GET` | `/api/depoimentos` | Lista depoimentos aprovados |
| `GET` | `/api/disponibilidade` | Retorna horários livres (`?data=YYYY-MM-DD&servico_id=ID`) |
| `POST` | `/api/agendamentos` | Cria agendamento, cadastra/atualiza cliente e envia e-mails |
| `GET` | `/api/agendamentos/publico/<token>` | Consulta detalhes da reserva pelo token único |
| `POST` | `/api/agendamentos/publico/<token>/confirmar` | Confirma presença da cliente |
| `POST` | `/api/agendamentos/publico/<token>/cancelar` | Cancela agendamento e libera o horário |
| `GET` / `POST` | `/api/avaliacao/<token>` | Consulta e registra avaliação pós-atendimento |

### Rotas Administrativas (Requer header `Authorization: Bearer <token>`)
| Método | Rota | Descrição |
| :--- | :--- | :--- |
| `POST` | `/api/admin/login` | Autentica administradora e retorna JWT |
| `GET` | `/api/admin/dashboard` | Métricas financeiras e operacionais (`?mes=YYYY-MM`) |
| `GET` | `/api/admin/agendamentos` | Lista agenda com filtros (`data_inicio`, `data_fim`, `status`, `busca`) |
| `PATCH` | `/api/admin/agendamentos/<id>/status` | Atualiza status com controle opcional de envio de e-mail |
| `GET` / `POST` / `PUT` / `DELETE` | `/api/admin/servicos` | CRUD completo de procedimentos |
| `GET` / `PUT` | `/api/admin/horarios` | Consulta e atualiza expediente semanal |
| `GET` / `POST` / `DELETE` | `/api/admin/bloqueios` | Gerencia folgas, feriados e bloqueios parciais |
| `GET` / `PATCH` | `/api/admin/clientes` | Lista clientes, histórico (`/clientes/<id>`) e salva observações |
| `GET` / `PATCH` / `DELETE` | `/api/admin/depoimentos` | Modera ou remove depoimentos |
| `GET` | `/api/admin/emails` | Histórico dos últimos e-mails disparados |
| `POST` | `/api/admin/lembretes/executar` | Dispara manualmente a verificação de lembretes 24h |

---

## ▶️ Como Rodar Localmente

### 1. Clone o repositório e crie o ambiente virtual
```bash
git clone <url-do-repositorio>
cd alubeauty

python3 -m venv .venv
source .venv/bin/activate        # Linux / macOS
# .venv\Scripts\activate         # Windows (PowerShell/CMD)
```

### 2. Instale as dependências
```bash
pip install -r requirements.txt
```

### 3. Configure as variáveis de ambiente
Crie o arquivo `.env` a partir do modelo:
```bash
cp .env.example .env
```

Ajuste os campos conforme necessário (veja a seção de e-mail abaixo).

### 4. Inicie o servidor
```bash
python backend/app.py
```

Na primeira execução, o banco `backend/alu_beauty.db` é criado e populado automaticamente com os 8 procedimentos iniciais, expediente padrão, 3 depoimentos e o usuário administrador definido no `.env`.

### Endereços locais
- **Site público:** `http://localhost:5000/`
- **Agendamento:** `http://localhost:5000/pages/agendamento.html`
- **Painel Administrativo:** `http://localhost:5000/admin`
- **Login Administrativo:** `http://localhost:5000/admin/login`

> **Credenciais padrão do `.env.example`:** `admin@alubeauty.com` / `alubeauty123` (altere no `.env` antes de usar em produção).

---

## 📧 Configuração de E-mail

Defina `EMAIL_PROVIDER` no arquivo `.env`:

- **`console` (padrão):** Não envia e-mails reais — imprime o conteúdo completo no terminal e registra em `email_logs`. Ideal para testes rápidos.
- **`smtp` (Gmail / Brevo / Zoho):**
  ```env
  EMAIL_PROVIDER=smtp
  EMAIL_FROM=Alu Beauty <seuemail@gmail.com>
  SMTP_HOST=smtp.gmail.com
  SMTP_PORT=587
  SMTP_USER=seuemail@gmail.com
  SMTP_PASSWORD=sua-senha-de-app
  SMTP_USE_TLS=true
  CLINIC_EMAIL=seuemail@gmail.com
  ```
  > Para contas Gmail, utilize uma **Senha de App** (requer Verificação em duas etapas ativa).
- **`resend` (recomendado para produção):**
  ```env
  EMAIL_PROVIDER=resend
  RESEND_API_KEY=re_sua_chave
  EMAIL_FROM=Alu Beauty <onboarding@resend.dev>
  ```

---

## 🐳 Rodando com Docker (Opcional)

```bash
docker build -t alu-beauty .
docker run -p 5000:5000 --env-file .env alu-beauty
```

> Para persistir o banco SQLite fora do container ao recriá-lo, monte um volume apontando o caminho do arquivo `DATABASE_PATH`.