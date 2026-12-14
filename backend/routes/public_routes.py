import re
import secrets
from flask import Blueprint, request, jsonify
from backend.database import get_connection
from backend.services.availability import get_available_slots, time_to_minutes, minutes_to_time
from backend.services.email_service import (
    send_booking_confirmation_to_client,
    send_new_booking_alert_to_clinic,
    send_status_update_email,
)

public_bp = Blueprint("public", __name__, url_prefix="/api")

EMAIL_REGEX = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")


@public_bp.get("/health")
def health():
    return jsonify({"status": "ok", "servico": "Alu Beauty API"})


@public_bp.get("/servicos")
def listar_servicos_publicos():
    apenas_destaque = request.args.get("destaque")
    conn = get_connection()
    try:
        if apenas_destaque == "1":
            rows = conn.execute(
                "SELECT id, nome, descricao, duracao_min, preco, icone, destaque FROM servicos WHERE ativo = 1 AND destaque = 1 ORDER BY id"
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT id, nome, descricao, duracao_min, preco, icone, destaque FROM servicos WHERE ativo = 1 ORDER BY id"
            ).fetchall()
        return jsonify([dict(r) for r in rows])
    finally:
        conn.close()


@public_bp.get("/depoimentos")
def listar_depoimentos_publicos():
    conn = get_connection()
    try:
        rows = conn.execute(
            """
            SELECT id, cliente_nome, tempo_cliente, nota, comentario, criado_em
            FROM depoimentos
            WHERE aprovado = 1 AND respondido = 1
            ORDER BY id DESC
            LIMIT 9
            """
        ).fetchall()
        return jsonify([dict(r) for r in rows])
    finally:
        conn.close()


@public_bp.get("/disponibilidade")
def consultar_disponibilidade():
    data = request.args.get("data", "").strip()
    servico_id = request.args.get("servico_id", type=int)

    if not data or not servico_id:
        return jsonify({"erro": "Informe os parâmetros 'data' (YYYY-MM-DD) e 'servico_id'."}), 400

    conn = get_connection()
    try:
        resultado = get_available_slots(conn, data, servico_id)
        status_code = resultado.pop("status_code", 200)
        return jsonify(resultado), status_code
    finally:
        conn.close()


@public_bp.post("/agendamentos")
def criar_agendamento():
    payload = request.get_json(silent=True) or {}

    nome = (payload.get("nome") or "").strip()
    email = (payload.get("email") or "").strip().lower()
    telefone = (payload.get("telefone") or "").strip()
    servico_id = payload.get("servico_id")
    data = (payload.get("data") or "").strip()
    hora_inicio = (payload.get("hora_inicio") or "").strip()
    observacoes = (payload.get("observacoes") or "").strip()

    if len(nome) < 2:
        return jsonify({"erro": "Informe seu nome completo."}), 400
    if not EMAIL_REGEX.match(email):
        return jsonify({"erro": "Informe um e-mail válido."}), 400
    if len(telefone) < 8:
        return jsonify({"erro": "Informe um telefone/WhatsApp válido."}), 400
    if not servico_id or not data or not hora_inicio:
        return jsonify({"erro": "Selecione serviço, data e horário."}), 400

    conn = get_connection()
    try:
        # BEGIN IMMEDIATE impede duas clientes reservarem o mesmo horário ao mesmo tempo
        conn.execute("BEGIN IMMEDIATE")

        disp = get_available_slots(conn, data, int(servico_id))
        if "erro" in disp:
            conn.rollback()
            return jsonify({"erro": disp["erro"]}), disp.get("status_code", 400)

        if hora_inicio not in disp["horarios"]:
            conn.rollback()
            return jsonify({
                "erro": "Este horário não está mais disponível. Por favor, escolha outro horário."
            }), 409

        servico = conn.execute(
            "SELECT id, nome, duracao_min, preco FROM servicos WHERE id = ?",
            (int(servico_id),),
        ).fetchone()

        # Upsert de cliente pelo e-mail (Mini-CRM automático)
        cliente = conn.execute("SELECT id FROM clientes WHERE email = ?", (email,)).fetchone()
        if cliente:
            cliente_id = cliente["id"]
            conn.execute(
                "UPDATE clientes SET nome = ?, telefone = ? WHERE id = ?",
                (nome, telefone, cliente_id),
            )
        else:
            cur = conn.execute(
                "INSERT INTO clientes (nome, email, telefone) VALUES (?, ?, ?)",
                (nome, email, telefone),
            )
            cliente_id = cur.lastrowid

        hora_fim = minutes_to_time(time_to_minutes(hora_inicio) + int(servico["duracao_min"]))
        token_publico = secrets.token_urlsafe(24)

        cur_ag = conn.execute(
            """
            INSERT INTO agendamentos
                (cliente_id, servico_id, data, hora_inicio, hora_fim, preco_no_agendamento, status, observacoes, token_publico)
            VALUES (?, ?, ?, ?, ?, ?, 'pendente', ?, ?)
            """,
            (
                cliente_id,
                servico["id"],
                data,
                hora_inicio,
                hora_fim,
                servico["preco"],
                observacoes,
                token_publico,
            ),
        )
        agendamento_id = cur_ag.lastrowid

        booking = {
            "id": agendamento_id,
            "cliente_nome": nome,
            "cliente_email": email,
            "cliente_telefone": telefone,
            "servico_nome": servico["nome"],
            "data": data,
            "hora_inicio": hora_inicio,
            "hora_fim": hora_fim,
            "preco_no_agendamento": float(servico["preco"]),
            "status": "pendente",
            "observacoes": observacoes,
            "token_publico": token_publico,
        }

        send_booking_confirmation_to_client(conn, booking)
        send_new_booking_alert_to_clinic(conn, booking)

        conn.commit()
        return jsonify({
            "mensagem": "Agendamento realizado com sucesso! Enviamos a confirmação para o seu e-mail.",
            "agendamento": booking,
        }), 201
    except Exception as exc:
        conn.rollback()
        return jsonify({"erro": f"Erro interno ao criar agendamento: {exc}"}), 500
    finally:
        conn.close()


def _get_booking_by_token(conn, token: str):
    row = conn.execute(
        """
        SELECT
            a.id, a.data, a.hora_inicio, a.hora_fim, a.preco_no_agendamento,
            a.status, a.observacoes, a.token_publico,
            c.nome AS cliente_nome, c.email AS cliente_email, c.telefone AS cliente_telefone,
            s.nome AS servico_nome, s.duracao_min
        FROM agendamentos a
        JOIN clientes c ON c.id = a.cliente_id
        JOIN servicos s ON s.id = a.servico_id
        WHERE a.token_publico = ?
        """,
        (token,),
    ).fetchone()
    return dict(row) if row else None


@public_bp.get("/agendamentos/publico/<token>")
def consultar_agendamento_publico(token: str):
    conn = get_connection()
    try:
        booking = _get_booking_by_token(conn, token)
        if not booking:
            return jsonify({"erro": "Agendamento não encontrado."}), 404
        return jsonify(booking)
    finally:
        conn.close()


@public_bp.post("/agendamentos/publico/<token>/confirmar")
def confirmar_agendamento_publico(token: str):
    conn = get_connection()
    try:
        booking = _get_booking_by_token(conn, token)
        if not booking:
            return jsonify({"erro": "Agendamento não encontrado."}), 404
        if booking["status"] in ("cancelado", "concluido", "faltou"):
            return jsonify({"erro": f"Não é possível confirmar um agendamento com status '{booking['status']}'."}), 400

        conn.execute("UPDATE agendamentos SET status = 'confirmado' WHERE id = ?", (booking["id"],))
        send_status_update_email(conn, booking, "confirmado")
        conn.commit()
        return jsonify({"mensagem": "Presença confirmada com sucesso!", "status": "confirmado"})
    finally:
        conn.close()


@public_bp.post("/agendamentos/publico/<token>/cancelar")
def cancelar_agendamento_publico(token: str):
    conn = get_connection()
    try:
        booking = _get_booking_by_token(conn, token)
        if not booking:
            return jsonify({"erro": "Agendamento não encontrado."}), 404
        if booking["status"] in ("concluido", "cancelado"):
            return jsonify({"erro": f"Agendamento já está '{booking['status']}'."}), 400

        conn.execute("UPDATE agendamentos SET status = 'cancelado' WHERE id = ?", (booking["id"],))
        send_status_update_email(conn, booking, "cancelado")
        conn.commit()
        return jsonify({"mensagem": "Agendamento cancelado e horário liberado com sucesso.", "status": "cancelado"})
    finally:
        conn.close()


@public_bp.get("/avaliacao/<token>")
def consultar_avaliacao(token: str):
    conn = get_connection()
    try:
        row = conn.execute(
            """
            SELECT d.id, d.cliente_nome, d.respondido, d.nota, d.comentario,
                   s.nome AS servico_nome, a.data
            FROM depoimentos d
            LEFT JOIN agendamentos a ON a.id = d.agendamento_id
            LEFT JOIN servicos s ON s.id = a.servico_id
            WHERE d.token_avaliacao = ?
            """,
            (token,),
        ).fetchone()
        if not row:
            return jsonify({"erro": "Link de avaliação inválido ou expirado."}), 404
        return jsonify(dict(row))
    finally:
        conn.close()


@public_bp.post("/avaliacao/<token>")
def enviar_avaliacao(token: str):
    payload = request.get_json(silent=True) or {}
    nota = payload.get("nota")
    comentario = (payload.get("comentario") or "").strip()

    try:
        nota = int(nota)
    except (TypeError, ValueError):
        return jsonify({"erro": "Selecione uma nota entre 1 e 5."}), 400

    if nota < 1 or nota > 5:
        return jsonify({"erro": "A nota deve ser entre 1 e 5."}), 400
    if len(comentario) < 5:
        return jsonify({"erro": "Escreva um breve comentário sobre sua experiência."}), 400

    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT id, respondido FROM depoimentos WHERE token_avaliacao = ?",
            (token,),
        ).fetchone()
        if not row:
            return jsonify({"erro": "Link de avaliação inválido."}), 404
        if row["respondido"]:
            return jsonify({"erro": "Esta avaliação já foi enviada. Obrigada!"}), 400

        conn.execute(
            """
            UPDATE depoimentos
            SET nota = ?, comentario = ?, respondido = 1, aprovado = 0
            WHERE id = ?
            """,
            (nota, comentario, row["id"]),
        )
        conn.commit()
        return jsonify({
            "mensagem": "Avaliação recebida com sucesso! Após aprovação, seu depoimento aparecerá no site."
        })
    finally:
        conn.close()
