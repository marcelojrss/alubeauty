import smtplib
import sqlite3
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
import requests
from backend.config import Config


def _format_date_br(date_str: str) -> str:
    try:
        y, m, d = date_str.split("-")
        return f"{d}/{m}/{y}"
    except Exception:
        return date_str


def _render_layout(title: str, body_html: str) -> str:
    return f"""
    <!DOCTYPE html>
    <html lang="pt-BR">
    <body style="margin:0;padding:0;background-color:#fff1f2;font-family:Arial,Helvetica,sans-serif;color:#4c0519;">
      <table width="100%" cellpadding="0" cellspacing="0" style="padding:24px 12px;">
        <tr>
          <td align="center">
            <table width="600" cellpadding="0" cellspacing="0" style="background:#ffffff;border-radius:16px;overflow:hidden;border:1px solid #fecdd3;">
              <tr>
                <td style="background:#e11d48;padding:24px;text-align:center;color:#ffffff;">
                  <h1 style="margin:0;font-size:22px;letter-spacing:0.5px;">{Config.CLINIC_NAME}</h1>
                </td>
              </tr>
              <tr>
                <td style="padding:28px 24px;font-size:15px;line-height:1.6;color:#374151;">
                  <h2 style="margin-top:0;color:#9f1239;font-size:20px;">{title}</h2>
                  {body_html}
                </td>
              </tr>
              <tr>
                <td style="background:#fff1f2;padding:16px 24px;text-align:center;font-size:12px;color:#881337;">
                  Este é um e-mail automático enviado por {Config.CLINIC_NAME}.
                </td>
              </tr>
            </table>
          </td>
        </tr>
      </table>
    </body>
    </html>
    """


def send_email(
    conn: sqlite3.Connection,
    to_email: str,
    subject: str,
    html_body: str,
    text_body: str,
    email_type: str,
) -> bool:
    provider = Config.EMAIL_PROVIDER
    status = "enviado"
    erro = ""

    try:
        if provider == "console":
            print("\n" + "=" * 65)
            print(f"[EMAIL CONSOLE | {email_type}]")
            print(f"Para:    {to_email}")
            print(f"Assunto: {subject}")
            print("-" * 65)
            print(text_body.strip())
            print("=" * 65 + "\n")

        elif provider == "resend":
            if not Config.RESEND_API_KEY:
                raise RuntimeError("RESEND_API_KEY não configurada no .env")
            resp = requests.post(
                "https://api.resend.com/emails",
                headers={
                    "Authorization": f"Bearer {Config.RESEND_API_KEY}",
                    "Content-Type": "application/json",
                },
                json={
                    "from": Config.EMAIL_FROM,
                    "to": [to_email],
                    "subject": subject,
                    "html": html_body,
                    "text": text_body,
                },
                timeout=15,
            )
            if resp.status_code >= 400:
                raise RuntimeError(f"Resend HTTP {resp.status_code}: {resp.text}")

        elif provider == "smtp":
            if not Config.SMTP_USER or not Config.SMTP_PASSWORD:
                raise RuntimeError("Credenciais SMTP_USER/SMTP_PASSWORD não configuradas no .env")
            msg = MIMEMultipart("alternative")
            msg["Subject"] = subject
            msg["From"] = Config.EMAIL_FROM
            msg["To"] = to_email
            msg.attach(MIMEText(text_body, "plain", "utf-8"))
            msg.attach(MIMEText(html_body, "html", "utf-8"))

            with smtplib.SMTP(Config.SMTP_HOST, Config.SMTP_PORT, timeout=15) as server:
                if Config.SMTP_USE_TLS:
                    server.starttls()
                server.login(Config.SMTP_USER, Config.SMTP_PASSWORD)
                server.sendmail(Config.SMTP_USER, [to_email], msg.as_string())
        else:
            raise RuntimeError(f"EMAIL_PROVIDER inválido: {provider}")

    except Exception as exc:
        status = "erro"
        erro = str(exc)
        print(f"[ERRO EMAIL] Falha ao enviar para {to_email}: {erro}")

    conn.execute(
        """
        INSERT INTO email_logs (destinatario, assunto, tipo, provedor, status, erro)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (to_email, subject, email_type, provider, status, erro),
    )
    return status == "enviado"


def send_booking_confirmation_to_client(conn: sqlite3.Connection, booking: dict) -> bool:
    data_br = _format_date_br(booking["data"])
    manage_url = f"{Config.BASE_URL}/pages/gerenciar-agendamento.html?token={booking['token_publico']}"
    subject = f"Agendamento recebido — {booking['servico_nome']} em {data_br}"

    body_html = f"""
      <p>Olá, <strong>{booking['cliente_nome']}</strong>!</p>
      <p>Recebemos sua solicitação de agendamento na <strong>{Config.CLINIC_NAME}</strong>. Confira os detalhes:</p>
      <div style="background:#fff1f2;border-radius:10px;padding:16px;margin:16px 0;">
        <p style="margin:4px 0;"><strong>Procedimento:</strong> {booking['servico_nome']}</p>
        <p style="margin:4px 0;"><strong>Data:</strong> {data_br}</p>
        <p style="margin:4px 0;"><strong>Horário:</strong> {booking['hora_inicio']} às {booking['hora_fim']}</p>
        <p style="margin:4px 0;"><strong>Valor estimado:</strong> R$ {booking['preco_no_agendamento']:.2f}</p>
      </div>
      <p>Precisa confirmar presença ou cancelar seu horário? Use o botão abaixo (não precisa de senha):</p>
      <p style="text-align:center;margin:24px 0;">
        <a href="{manage_url}" style="background:#e11d48;color:#ffffff;padding:12px 24px;border-radius:999px;text-decoration:none;font-weight:bold;">
          Gerenciar meu Agendamento
        </a>
      </p>
    """
    text_body = (
        f"Olá, {booking['cliente_nome']}!\n"
        f"Recebemos seu agendamento na {Config.CLINIC_NAME}.\n"
        f"Procedimento: {booking['servico_nome']}\n"
        f"Data: {data_br} às {booking['hora_inicio']} - {booking['hora_fim']}\n"
        f"Valor estimado: R$ {booking['preco_no_agendamento']:.2f}\n"
        f"Para confirmar ou cancelar: {manage_url}\n"
    )
    return send_email(
        conn,
        booking["cliente_email"],
        subject,
        _render_layout("Seu agendamento foi registrado!", body_html),
        text_body,
        "confirmacao_cliente",
    )


def send_new_booking_alert_to_clinic(conn: sqlite3.Connection, booking: dict) -> bool:
    data_br = _format_date_br(booking["data"])
    admin_url = f"{Config.BASE_URL}/admin"
    subject = f"Novo agendamento: {booking['cliente_nome']} — {data_br} {booking['hora_inicio']}"

    body_html = f"""
      <p>Um novo agendamento acabou de entrar pelo site:</p>
      <ul>
        <li><strong>Cliente:</strong> {booking['cliente_nome']} ({booking['cliente_email']} / {booking['cliente_telefone']})</li>
        <li><strong>Serviço:</strong> {booking['servico_nome']}</li>
        <li><strong>Data e hora:</strong> {data_br} das {booking['hora_inicio']} às {booking['hora_fim']}</li>
        <li><strong>Observações:</strong> {booking.get('observacoes') or 'Nenhuma'}</li>
      </ul>
      <p><a href="{admin_url}" style="color:#e11d48;font-weight:bold;">Abrir Painel Administrativo</a></p>
    """
    text_body = (
        f"Novo agendamento no site!\n"
        f"Cliente: {booking['cliente_nome']} ({booking['cliente_email']} / {booking['cliente_telefone']})\n"
        f"Serviço: {booking['servico_nome']}\n"
        f"Data: {data_br} ({booking['hora_inicio']} - {booking['hora_fim']})\n"
        f"Painel: {admin_url}\n"
    )
    return send_email(
        conn,
        Config.CLINIC_EMAIL,
        subject,
        _render_layout("Novo horário agendado", body_html),
        text_body,
        "alerta_clinica",
    )


def send_status_update_email(conn: sqlite3.Connection, booking: dict, novo_status: str) -> bool:
    data_br = _format_date_br(booking["data"])
    labels = {
        "confirmado": ("Agendamento Confirmado", "Seu horário está confirmado! Esperamos por você."),
        "cancelado": ("Agendamento Cancelado", "Seu agendamento foi cancelado e o horário foi liberado na agenda."),
        "concluido": ("Atendimento Concluído", "Obrigado por visitar a Alu Beauty! Esperamos que tenha amado o resultado."),
    }
    if novo_status not in labels:
        return False

    titulo, mensagem = labels[novo_status]
    subject = f"{titulo} — {booking['servico_nome']} ({data_br})"
    body_html = f"""
      <p>Olá, <strong>{booking['cliente_nome']}</strong>!</p>
      <p>{mensagem}</p>
      <p><strong>Serviço:</strong> {booking['servico_nome']}<br/>
         <strong>Data:</strong> {data_br} às {booking['hora_inicio']}</p>
    """
    text_body = f"Olá, {booking['cliente_nome']}! {mensagem} ({booking['servico_nome']} em {data_br} às {booking['hora_inicio']})."
    return send_email(
        conn,
        booking["cliente_email"],
        subject,
        _render_layout(titulo, body_html),
        text_body,
        f"status_{novo_status}",
    )


def send_reminder_24h_email(conn: sqlite3.Connection, booking: dict) -> bool:
    data_br = _format_date_br(booking["data"])
    manage_url = f"{Config.BASE_URL}/pages/gerenciar-agendamento.html?token={booking['token_publico']}"
    subject = f"Lembrete: seu horário na Alu Beauty é amanhã ({data_br} às {booking['hora_inicio']})"

    body_html = f"""
      <p>Olá, <strong>{booking['cliente_nome']}</strong>!</p>
      <p>Passando para lembrar do seu momento de autocuidado na <strong>{Config.CLINIC_NAME}</strong>:</p>
      <div style="background:#fff1f2;border-radius:10px;padding:16px;margin:16px 0;">
        <p style="margin:4px 0;"><strong>Procedimento:</strong> {booking['servico_nome']}</p>
        <p style="margin:4px 0;"><strong>Data:</strong> {data_br}</p>
        <p style="margin:4px 0;"><strong>Horário:</strong> {booking['hora_inicio']}</p>
      </div>
      <p>Se acontecer algum imprevisto, você pode avisar ou cancelar clicando abaixo:</p>
      <p style="text-align:center;margin:20px 0;">
        <a href="{manage_url}" style="background:#e11d48;color:#ffffff;padding:12px 24px;border-radius:999px;text-decoration:none;font-weight:bold;">
          Confirmar ou Cancelar
        </a>
      </p>
    """
    text_body = (
        f"Lembrete Alu Beauty: {booking['servico_nome']} em {data_br} às {booking['hora_inicio']}.\n"
        f"Confirmar ou cancelar: {manage_url}"
    )
    return send_email(
        conn,
        booking["cliente_email"],
        subject,
        _render_layout("Lembrete do seu horário", body_html),
        text_body,
        "lembrete_24h",
    )


def send_review_invitation_email(conn: sqlite3.Connection, booking: dict, token_avaliacao: str) -> bool:
    review_url = f"{Config.BASE_URL}/pages/avaliar.html?token={token_avaliacao}"
    subject = "Como foi sua experiência na Alu Beauty? Avalie seu atendimento"

    body_html = f"""
      <p>Olá, <strong>{booking['cliente_nome']}</strong>!</p>
      <p>Seu procedimento de <strong>{booking['servico_nome']}</strong> foi concluído e adoraríamos saber o que você achou.</p>
      <p>Leva menos de 1 minuto e ajuda muito o nosso trabalho:</p>
      <p style="text-align:center;margin:24px 0;">
        <a href="{review_url}" style="background:#e11d48;color:#ffffff;padding:12px 24px;border-radius:999px;text-decoration:none;font-weight:bold;">
          Deixar minha Avaliação
        </a>
      </p>
    """
    text_body = (
        f"Olá, {booking['cliente_nome']}! Como foi seu atendimento de {booking['servico_nome']}?\n"
        f"Avalie aqui: {review_url}"
    )
    return send_email(
        conn,
        booking["cliente_email"],
        subject,
        _render_layout("Sua opinião é muito importante!", body_html),
        text_body,
        "convite_avaliacao",
    )
