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
| **Banco de Dados** | SQLite (com schema relacional de 8 tabelas e *seed* automático inicial) |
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
    ├── schema.sql                       # Modelagem relacional (8 tabelas)
    ├── routes/
    │   ├── public_routes.py             # Endpoints públicos (/api/...)
    │   └── admin_routes.py              # Endpoints administrativos (/api/admin/...)
    └── services/
        ├── availability.py              # Motor de cálculo de horários livres e prevenção de conflitos
        ├── email_service.py             # Templates HTML e disparo via Console, SMTP ou Resend
        └── scheduler.py                 # Job de lembretes automáticos (24h)
```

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