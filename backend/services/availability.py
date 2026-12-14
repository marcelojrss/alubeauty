from datetime import datetime, date
import sqlite3
from backend.config import Config


def time_to_minutes(hhmm: str) -> int:
    hours, minutes = hhmm.strip().split(":")
    return int(hours) * 60 + int(minutes)


def minutes_to_time(total_minutes: int) -> str:
    hours = total_minutes // 60
    minutes = total_minutes % 60
    return f"{hours:02d}:{minutes:02d}"


def intervals_overlap(start_a: int, end_a: int, start_b: int, end_b: int) -> bool:
    """Retorna True se dois intervalos [start, end) se sobrepõem."""
    return start_a < end_b and start_b < end_a


def get_available_slots(
    conn: sqlite3.Connection,
    date_str: str,
    servico_id: int,
    now_dt: datetime | None = None,
) -> dict:
    """
    Calcula os horários realmente livres para uma data e serviço específicos,
    cruzando:
      1. Duração do procedimento
      2. Horário de funcionamento do dia da semana + intervalo de almoço
      3. Bloqueios cadastrados (dia inteiro ou parciais)
      4. Agendamentos já ativos (pendente ou confirmado)
      5. Antecedência mínima se a data for hoje
    """
    try:
        target_date = datetime.strptime(date_str, "%Y-%m-%d").date()
    except ValueError:
        return {"erro": "Data inválida. Use o formato YYYY-MM-DD.", "status_code": 400}

    now = now_dt or datetime.now()
    today = now.date()

    servico = conn.execute(
        "SELECT id, nome, duracao_min, preco, ativo FROM servicos WHERE id = ?",
        (servico_id,),
    ).fetchone()

    if not servico or not servico["ativo"]:
        return {"erro": "Serviço não encontrado ou inativo.", "status_code": 404}

    if target_date < today:
        return {
            "data": date_str,
            "servico_id": servico_id,
            "duracao_min": servico["duracao_min"],
            "disponivel": False,
            "motivo": "Não é possível agendar em datas passadas.",
            "horarios": [],
        }

    weekday = target_date.weekday()  # 0=Seg .. 6=Dom
    expediente = conn.execute(
        "SELECT * FROM horarios_funcionamento WHERE dia_semana = ?",
        (weekday,),
    ).fetchone()

    if not expediente or not expediente["aberto"]:
        return {
            "data": date_str,
            "servico_id": servico_id,
            "duracao_min": servico["duracao_min"],
            "disponivel": False,
            "motivo": "A clínica não funciona neste dia da semana.",
            "horarios": [],
        }

    bloqueios = conn.execute(
        "SELECT * FROM bloqueios_agenda WHERE data = ?",
        (date_str,),
    ).fetchall()

    for b in bloqueios:
        if b["dia_inteiro"]:
            return {
                "data": date_str,
                "servico_id": servico_id,
                "duracao_min": servico["duracao_min"],
                "disponivel": False,
                "motivo": f"Agenda bloqueada nesta data ({b['motivo']}).",
                "horarios": [],
            }

    # Monta lista de intervalos ocupados [inicio_min, fim_min)
    ocupados: list[tuple[int, int]] = []

    if expediente["intervalo_inicio"] and expediente["intervalo_fim"]:
        ocupados.append((
            time_to_minutes(expediente["intervalo_inicio"]),
            time_to_minutes(expediente["intervalo_fim"]),
        ))

    for b in bloqueios:
        if b["hora_inicio"] and b["hora_fim"]:
            ocupados.append((
                time_to_minutes(b["hora_inicio"]),
                time_to_minutes(b["hora_fim"]),
            ))

    agendamentos = conn.execute(
        """
        SELECT hora_inicio, hora_fim
        FROM agendamentos
        WHERE data = ? AND status IN ('pendente', 'confirmado')
        """,
        (date_str,),
    ).fetchall()

    for ag in agendamentos:
        ocupados.append((
            time_to_minutes(ag["hora_inicio"]),
            time_to_minutes(ag["hora_fim"]),
        ))

    abertura = time_to_minutes(expediente["hora_abertura"])
    fechamento = time_to_minutes(expediente["hora_fechamento"])
    duracao = int(servico["duracao_min"])
    step = Config.SLOT_STEP_MINUTES

    min_start_today = None
    if target_date == today:
        min_start_today = now.hour * 60 + now.minute + Config.MIN_ADVANCE_MINUTES

    horarios_livres: list[str] = []
    cursor = abertura
    while cursor + duracao <= fechamento:
        slot_start = cursor
        slot_end = cursor + duracao

        if min_start_today is not None and slot_start < min_start_today:
            cursor += step
            continue

        conflito = any(
            intervals_overlap(slot_start, slot_end, occ_start, occ_end)
            for occ_start, occ_end in ocupados
        )
        if not conflito:
            horarios_livres.append(minutes_to_time(slot_start))

        cursor += step

    return {
        "data": date_str,
        "servico_id": servico_id,
        "servico_nome": servico["nome"],
        "duracao_min": duracao,
        "disponivel": len(horarios_livres) > 0,
        "motivo": None if horarios_livres else "Todos os horários desta data já estão ocupados.",
        "horarios": horarios_livres,
    }
