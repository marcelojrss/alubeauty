from datetime import datetime, timedelta
from backend.database import get_connection
from backend.services.email_service import send_reminder_24h_email


def process_24h_reminders(db_path: str | None = None, now_dt: datetime | None = None) -> int:
    """
    Procura agendamentos ativos (pendente/confirmado) dentro das próximas 24 horas
    que ainda não receberam lembrete e dispara o e-mail.
    Retorna a quantidade de lembretes enviados.
    """
    now = now_dt or datetime.now()
    limit = now + timedelta(hours=24)

    conn = get_connection(db_path)
    enviados = 0
    try:
        rows = conn.execute(
            """
            SELECT
                a.id, a.data, a.hora_inicio, a.hora_fim, a.preco_no_agendamento,
                a.token_publico, a.observacoes,
                c.nome AS cliente_nome, c.email AS cliente_email, c.telefone AS cliente_telefone,
                s.nome AS servico_nome
            FROM agendamentos a
            JOIN clientes c ON c.id = a.cliente_id
            JOIN servicos s ON s.id = a.servico_id
            WHERE a.status IN ('pendente', 'confirmado')
              AND a.lembrete_enviado = 0
            """
        ).fetchall()

        for row in rows:
            booking = dict(row)
            ag_dt = datetime.strptime(f"{booking['data']} {booking['hora_inicio']}", "%Y-%m-%d %H:%M")
            if now <= ag_dt <= limit:
                ok = send_reminder_24h_email(conn, booking)
                if ok:
                    conn.execute(
                        "UPDATE agendamentos SET lembrete_enviado = 1 WHERE id = ?",
                        (booking["id"],),
                    )
                    enviados += 1
        conn.commit()
    finally:
        conn.close()

    return enviados


def start_scheduler():
    """Inicia o APScheduler em background para checar lembretes a cada 30 min."""
    try:
        from apscheduler.schedulers.background import BackgroundScheduler
    except ImportError:
        print("[SCHEDULER] APScheduler não instalado. Lembretes automáticos desativados.")
        return None

    scheduler = BackgroundScheduler(daemon=True)
    scheduler.add_job(
        func=process_24h_reminders,
        trigger="interval",
        minutes=30,
        id="lembretes_24h",
        replace_existing=True,
    )
    scheduler.start()
    print("[SCHEDULER] Rotina de lembretes 24h iniciada (intervalo: 30 min).")
    return scheduler
