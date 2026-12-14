import secrets
from datetime import date
from flask import Blueprint, request, jsonify, g
from backend.auth import admin_required, generate_token, verify_password
from backend.database import get_connection
from backend.services.email_service import send_status_update_email, send_review_invitation_email
from backend.services.scheduler import process_24h_reminders

admin_bp = Blueprint("admin", __name__, url_prefix="/api/admin")

VALID_STATUSES = {"pendente", "confirmado", "concluido", "cancelado", "faltou"}


@admin_bp.post("/login")
def login():
    payload = request.get_json(silent=True) or {}
    email = (payload.get("email") or "").strip().lower()
    senha = payload.get("senha") or ""

    conn = get_connection()
    try:
        admin = conn.execute(
            "SELECT id, nome, email, senha_hash FROM admins WHERE email = ?",
            (email,),
        ).fetchone()
    finally:
        conn.close()

    if not admin or not verify_password(admin["senha_hash"], senha):
        return jsonify({"erro": "E-mail ou senha inválidos."}), 401

    token = generate_token(admin["id"], admin["email"], admin["nome"])
    return jsonify({
        "token": token,
        "admin": {"id": admin["id"], "nome": admin["nome"], "email": admin["email"]},
    })


@admin_bp.get("/me")
@admin_required
def me():
    return jsonify({"admin": g.admin})


# ======================================================================
# DASHBOARD FINANCEIRO & MÉTRICAS
# ======================================================================
@admin_bp.get("/dashboard")
@admin_required
def dashboard():
    mes = request.args.get("mes") or date.today().strftime("%Y-%m")
    like_pattern = f"{mes}-%"

    conn = get_connection()
    try:
        resumo = conn.execute(
            """
            SELECT
                COUNT(*) AS total,
                SUM(CASE WHEN status = 'concluido' THEN 1 ELSE 0 END) AS concluidos,
                SUM(CASE WHEN status IN ('pendente', 'confirmado') THEN 1 ELSE 0 END) AS ativos,
                SUM(CASE WHEN status IN ('cancelado', 'faltou') THEN 1 ELSE 0 END) AS perdidos,
                COALESCE(SUM(CASE WHEN status = 'concluido' THEN preco_no_agendamento ELSE 0 END), 0) AS faturamento_realizado,
                COALESCE(SUM(CASE WHEN status IN ('pendente', 'confirmado') THEN preco_no_agendamento ELSE 0 END), 0) AS faturamento_previsto
            FROM agendamentos
            WHERE data LIKE ?
            """,
            (like_pattern,),
        ).fetchone()

        top_servicos = conn.execute(
            """
            SELECT s.nome, COUNT(a.id) AS quantidade,
                   COALESCE(SUM(CASE WHEN a.status = 'concluido' THEN a.preco_no_agendamento ELSE 0 END), 0) AS receita
            FROM agendamentos a
            JOIN servicos s ON s.id = a.servico_id
            WHERE a.data LIKE ? AND a.status != 'cancelado'
            GROUP BY s.id
            ORDER BY quantidade DESC
            LIMIT 5
            """,
            (like_pattern,),
        ).fetchall()

        depoimentos_pendentes = conn.execute(
            "SELECT COUNT(*) FROM depoimentos WHERE respondido = 1 AND aprovado = 0"
        ).fetchone()[0]

        total_clientes = conn.execute("SELECT COUNT(*) FROM clientes").fetchone()[0]

        total = resumo["total"] or 0
        perdidos = resumo["perdidos"] or 0
        taxa_cancelamento = round((perdidos / total) * 100, 1) if total > 0 else 0.0

        return jsonify({
            "mes": mes,
            "total_agendamentos": total,
            "concluidos": resumo["concluidos"] or 0,
            "ativos": resumo["ativos"] or 0,
            "cancelados_ou_faltas": perdidos,
            "taxa_cancelamento_pct": taxa_cancelamento,
            "faturamento_realizado": float(resumo["faturamento_realizado"] or 0),
            "faturamento_previsto": float(resumo["faturamento_previsto"] or 0),
            "total_clientes": total_clientes,
            "depoimentos_pendentes": depoimentos_pendentes,
            "top_servicos": [dict(r) for r in top_servicos],
        })
    finally:
        conn.close()


# ======================================================================
# AGENDAMENTOS
# ======================================================================
@admin_bp.get("/agendamentos")
@admin_required
def listar_agendamentos():
    data = request.args.get("data", "").strip()
    data_inicio = request.args.get("data_inicio", "").strip()
    data_fim = request.args.get("data_fim", "").strip()
    status = request.args.get("status", "").strip()
    busca = request.args.get("busca", "").strip()

    query = """
        SELECT
            a.id, a.data, a.hora_inicio, a.hora_fim, a.preco_no_agendamento,
            a.status, a.observacoes, a.lembrete_enviado, a.avaliacao_enviada, a.criado_em,
            c.id AS cliente_id, c.nome AS cliente_nome, c.email AS cliente_email, c.telefone AS cliente_telefone,
            s.id AS servico_id, s.nome AS servico_nome
        FROM agendamentos a
        JOIN clientes c ON c.id = a.cliente_id
        JOIN servicos s ON s.id = a.servico_id
        WHERE 1 = 1
    """
    params = []

    if data:
        query += " AND a.data = ?"
        params.append(data)
    if data_inicio:
        query += " AND a.data >= ?"
        params.append(data_inicio)
    if data_fim:
        query += " AND a.data <= ?"
        params.append(data_fim)
    if status in VALID_STATUSES:
        query += " AND a.status = ?"
        params.append(status)
    if busca:
        query += " AND (c.nome LIKE ? OR c.email LIKE ? OR s.nome LIKE ?)"
        like = f"%{busca}%"
        params.extend([like, like, like])

    query += " ORDER BY a.data DESC, a.hora_inicio ASC"

    conn = get_connection()
    try:
        rows = conn.execute(query, params).fetchall()
        return jsonify([dict(r) for r in rows])
    finally:
        conn.close()


@admin_bp.patch("/agendamentos/<int:agendamento_id>/status")
@admin_required
def atualizar_status_agendamento(agendamento_id: int):
    payload = request.get_json(silent=True) or {}
    novo_status = (payload.get("status") or "").strip().lower()
    notificar_cliente = bool(payload.get("notificar_cliente", True))

    if novo_status not in VALID_STATUSES:
        return jsonify({"erro": f"Status inválido. Use um de: {sorted(VALID_STATUSES)}"}), 400

    conn = get_connection()
    try:
        row = conn.execute(
            """
            SELECT
                a.id, a.data, a.hora_inicio, a.hora_fim, a.preco_no_agendamento,
                a.status, a.avaliacao_enviada, a.token_publico,
                c.nome AS cliente_nome, c.email AS cliente_email, c.telefone AS cliente_telefone,
                s.nome AS servico_nome
            FROM agendamentos a
            JOIN clientes c ON c.id = a.cliente_id
            JOIN servicos s ON s.id = a.servico_id
            WHERE a.id = ?
            """,
            (agendamento_id,),
        ).fetchone()

        if not row:
            return jsonify({"erro": "Agendamento não encontrado."}), 404

        booking = dict(row)

        # Evita atualização redundante e disparo duplicado de e-mail
        if booking["status"] == novo_status:
            return jsonify({
                "mensagem": f"O agendamento já está com status '{novo_status}'.",
                "status": novo_status,
                "email_enviado": False,
            })

        conn.execute(
            "UPDATE agendamentos SET status = ? WHERE id = ?",
            (novo_status, agendamento_id),
        )

        email_enviado = False

        if notificar_cliente:
            # Notifica cliente sobre mudança relevante de status
            if novo_status in ("confirmado", "cancelado"):
                email_enviado = send_status_update_email(conn, booking, novo_status)

            # Se concluiu, gera token de avaliação e convida cliente a deixar depoimento
            elif novo_status == "concluido" and not booking["avaliacao_enviada"]:
                token_av = secrets.token_urlsafe(20)
                conn.execute(
                    """
                    INSERT OR IGNORE INTO depoimentos
                        (agendamento_id, cliente_nome, tempo_cliente, token_avaliacao, respondido, aprovado)
                    VALUES (?, ?, 'Cliente verificada', ?, 0, 0)
                    """,
                    (agendamento_id, booking["cliente_nome"], token_av),
                )
                email_enviado = send_review_invitation_email(conn, booking, token_av)
                if email_enviado:
                    conn.execute(
                        "UPDATE agendamentos SET avaliacao_enviada = 1 WHERE id = ?",
                        (agendamento_id,),
                    )

        conn.commit()
        return jsonify({
            "mensagem": f"Status atualizado para '{novo_status}'.",
            "status": novo_status,
            "email_enviado": email_enviado,
        })
    finally:
        conn.close()


# ======================================================================
# CRUD DE SERVIÇOS
# ======================================================================
@admin_bp.get("/servicos")
@admin_required
def listar_servicos_admin():
    conn = get_connection()
    try:
        rows = conn.execute("SELECT * FROM servicos ORDER BY id").fetchall()
        return jsonify([dict(r) for r in rows])
    finally:
        conn.close()


@admin_bp.post("/servicos")
@admin_required
def criar_servico():
    payload = request.get_json(silent=True) or {}
    nome = (payload.get("nome") or "").strip()
    descricao = (payload.get("descricao") or "").strip()
    duracao_min = payload.get("duracao_min")
    preco = payload.get("preco")
    icone = (payload.get("icone") or "feather").strip()
    destaque = 1 if payload.get("destaque", True) else 0

    if not nome or not descricao or not duracao_min or preco is None:
        return jsonify({"erro": "Preencha nome, descrição, duração (min) e preço."}), 400

    conn = get_connection()
    try:
        cur = conn.execute(
            """
            INSERT INTO servicos (nome, descricao, duracao_min, preco, icone, ativo, destaque)
            VALUES (?, ?, ?, ?, ?, 1, ?)
            """,
            (nome, descricao, int(duracao_min), float(preco), icone, destaque),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM servicos WHERE id = ?", (cur.lastrowid,)).fetchone()
        return jsonify(dict(row)), 201
    finally:
        conn.close()


@admin_bp.put("/servicos/<int:servico_id>")
@admin_required
def atualizar_servico(servico_id: int):
    payload = request.get_json(silent=True) or {}
    conn = get_connection()
    try:
        atual = conn.execute("SELECT * FROM servicos WHERE id = ?", (servico_id,)).fetchone()
        if not atual:
            return jsonify({"erro": "Serviço não encontrado."}), 404

        nome = (payload.get("nome") or atual["nome"]).strip()
        descricao = (payload.get("descricao") or atual["descricao"]).strip()
        duracao_min = int(payload.get("duracao_min", atual["duracao_min"]))
        preco = float(payload.get("preco", atual["preco"]))
        icone = (payload.get("icone") or atual["icone"]).strip()
        ativo = 1 if payload.get("ativo", bool(atual["ativo"])) else 0
        destaque = 1 if payload.get("destaque", bool(atual["destaque"])) else 0

        conn.execute(
            """
            UPDATE servicos
            SET nome = ?, descricao = ?, duracao_min = ?, preco = ?, icone = ?, ativo = ?, destaque = ?
            WHERE id = ?
            """,
            (nome, descricao, duracao_min, preco, icone, ativo, destaque, servico_id),
        )
        conn.commit()
        atualizado = conn.execute("SELECT * FROM servicos WHERE id = ?", (servico_id,)).fetchone()
        return jsonify(dict(atualizado))
    finally:
        conn.close()


@admin_bp.delete("/servicos/<int:servico_id>")
@admin_required
def remover_servico(servico_id: int):
    conn = get_connection()
    try:
        vinculados = conn.execute(
            "SELECT COUNT(*) FROM agendamentos WHERE servico_id = ?", (servico_id,)
        ).fetchone()[0]
        if vinculados > 0:
            # Preserva histórico financeiro/agendamentos apenas desativando o serviço
            conn.execute("UPDATE servicos SET ativo = 0 WHERE id = ?", (servico_id,))
            conn.commit()
            return jsonify({"mensagem": "Serviço possui agendamentos no histórico e foi desativado."})

        conn.execute("DELETE FROM servicos WHERE id = ?", (servico_id,))
        conn.commit()
        return jsonify({"mensagem": "Serviço removido com sucesso."})
    finally:
        conn.close()


# ======================================================================
# HORÁRIOS DE FUNCIONAMENTO & BLOQUEIOS
# ======================================================================
@admin_bp.get("/horarios")
@admin_required
def listar_horarios():
    conn = get_connection()
    try:
        rows = conn.execute("SELECT * FROM horarios_funcionamento ORDER BY dia_semana").fetchall()
        return jsonify([dict(r) for r in rows])
    finally:
        conn.close()


@admin_bp.put("/horarios")
@admin_required
def atualizar_horarios():
    itens = request.get_json(silent=True)
    if not isinstance(itens, list):
        return jsonify({"erro": "Envie uma lista de horários por dia_semana."}), 400

    conn = get_connection()
    try:
        for item in itens:
            conn.execute(
                """
                UPDATE horarios_funcionamento
                SET aberto = ?, hora_abertura = ?, hora_fechamento = ?, intervalo_inicio = ?, intervalo_fim = ?
                WHERE dia_semana = ?
                """,
                (
                    1 if item.get("aberto") else 0,
                    item.get("hora_abertura", "09:00"),
                    item.get("hora_fechamento", "18:00"),
                    item.get("intervalo_inicio") or None,
                    item.get("intervalo_fim") or None,
                    int(item["dia_semana"]),
                ),
            )
        conn.commit()
        return jsonify({"mensagem": "Horários de funcionamento atualizados."})
    finally:
        conn.close()


@admin_bp.get("/bloqueios")
@admin_required
def listar_bloqueios():
    conn = get_connection()
    try:
        rows = conn.execute("SELECT * FROM bloqueios_agenda ORDER BY data DESC, hora_inicio ASC").fetchall()
        return jsonify([dict(r) for r in rows])
    finally:
        conn.close()


@admin_bp.post("/bloqueios")
@admin_required
def criar_bloqueio():
    payload = request.get_json(silent=True) or {}
    data = (payload.get("data") or "").strip()
    dia_inteiro = 1 if payload.get("dia_inteiro") else 0
    hora_inicio = (payload.get("hora_inicio") or "").strip() or None
    hora_fim = (payload.get("hora_fim") or "").strip() or None
    motivo = (payload.get("motivo") or "Bloqueio manual").strip()

    if not data:
        return jsonify({"erro": "Informe a data (YYYY-MM-DD)."}), 400
    if not dia_inteiro and (not hora_inicio or not hora_fim):
        return jsonify({"erro": "Para bloqueio parcial, informe hora_inicio e hora_fim."}), 400

    conn = get_connection()
    try:
        cur = conn.execute(
            """
            INSERT INTO bloqueios_agenda (data, hora_inicio, hora_fim, dia_inteiro, motivo)
            VALUES (?, ?, ?, ?, ?)
            """,
            (data, hora_inicio, hora_fim, dia_inteiro, motivo),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM bloqueios_agenda WHERE id = ?", (cur.lastrowid,)).fetchone()
        return jsonify(dict(row)), 201
    finally:
        conn.close()


@admin_bp.delete("/bloqueios/<int:bloqueio_id>")
@admin_required
def remover_bloqueio(bloqueio_id: int):
    conn = get_connection()
    try:
        conn.execute("DELETE FROM bloqueios_agenda WHERE id = ?", (bloqueio_id,))
        conn.commit()
        return jsonify({"mensagem": "Bloqueio removido."})
    finally:
        conn.close()


# ======================================================================
# MINI-CRM DE CLIENTES
# ======================================================================
@admin_bp.get("/clientes")
@admin_required
def listar_clientes():
    conn = get_connection()
    try:
        rows = conn.execute(
            """
            SELECT
                c.*,
                COUNT(a.id) AS total_agendamentos,
                MAX(a.data) AS ultimo_agendamento
            FROM clientes c
            LEFT JOIN agendamentos a ON a.cliente_id = c.id
            GROUP BY c.id
            ORDER BY c.criado_em DESC
            """
        ).fetchall()
        return jsonify([dict(r) for r in rows])
    finally:
        conn.close()


@admin_bp.get("/clientes/<int:cliente_id>")
@admin_required
def detalhar_cliente(cliente_id: int):
    conn = get_connection()
    try:
        cliente = conn.execute("SELECT * FROM clientes WHERE id = ?", (cliente_id,)).fetchone()
        if not cliente:
            return jsonify({"erro": "Cliente não encontrada."}), 404
        historico = conn.execute(
            """
            SELECT a.id, a.data, a.hora_inicio, a.status, a.preco_no_agendamento, a.observacoes,
                   s.nome AS servico_nome
            FROM agendamentos a
            JOIN servicos s ON s.id = a.servico_id
            WHERE a.cliente_id = ?
            ORDER BY a.data DESC, a.hora_inicio DESC
            """,
            (cliente_id,),
        ).fetchall()
        data = dict(cliente)
        data["historico"] = [dict(h) for h in historico]
        return jsonify(data)
    finally:
        conn.close()


@admin_bp.patch("/clientes/<int:cliente_id>")
@admin_required
def atualizar_cliente(cliente_id: int):
    payload = request.get_json(silent=True) or {}
    observacoes = payload.get("observacoes")
    telefone = payload.get("telefone")

    conn = get_connection()
    try:
        atual = conn.execute("SELECT * FROM clientes WHERE id = ?", (cliente_id,)).fetchone()
        if not atual:
            return jsonify({"erro": "Cliente não encontrada."}), 404

        conn.execute(
            "UPDATE clientes SET observacoes = ?, telefone = ? WHERE id = ?",
            (
                observacoes if observacoes is not None else atual["observacoes"],
                telefone if telefone is not None else atual["telefone"],
                cliente_id,
            ),
        )
        conn.commit()
        return jsonify({"mensagem": "Ficha da cliente atualizada."})
    finally:
        conn.close()


# ======================================================================
# MODERAÇÃO DE DEPOIMENTOS & LOGS DE E-MAIL
# ======================================================================
@admin_bp.get("/depoimentos")
@admin_required
def listar_depoimentos_admin():
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT * FROM depoimentos WHERE respondido = 1 ORDER BY aprovado ASC, id DESC"
        ).fetchall()
        return jsonify([dict(r) for r in rows])
    finally:
        conn.close()


@admin_bp.patch("/depoimentos/<int:depoimento_id>")
@admin_required
def moderar_depoimento(depoimento_id: int):
    payload = request.get_json(silent=True) or {}
    aprovado = 1 if payload.get("aprovado") else 0
    conn = get_connection()
    try:
        conn.execute("UPDATE depoimentos SET aprovado = ? WHERE id = ?", (aprovado, depoimento_id))
        conn.commit()
        return jsonify({"mensagem": "Depoimento atualizado.", "aprovado": bool(aprovado)})
    finally:
        conn.close()


@admin_bp.delete("/depoimentos/<int:depoimento_id>")
@admin_required
def remover_depoimento(depoimento_id: int):
    conn = get_connection()
    try:
        conn.execute("DELETE FROM depoimentos WHERE id = ?", (depoimento_id,))
        conn.commit()
        return jsonify({"mensagem": "Depoimento removido."})
    finally:
        conn.close()


@admin_bp.get("/emails")
@admin_required
def listar_email_logs():
    conn = get_connection()
    try:
        rows = conn.execute("SELECT * FROM email_logs ORDER BY id DESC LIMIT 50").fetchall()
        return jsonify([dict(r) for r in rows])
    finally:
        conn.close()


@admin_bp.post("/lembretes/executar")
@admin_required
def disparar_lembretes_manual():
    enviados = process_24h_reminders()
    return jsonify({"mensagem": f"Verificação concluída. {enviados} lembrete(s) enviado(s).", "enviados": enviados})
