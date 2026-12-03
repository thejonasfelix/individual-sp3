import asyncio
from collections import deque
from datetime import datetime
from functools import partial
import os
from pathlib import Path
import random
import time as t

try:
  from dotenv import load_dotenv
except ImportError:
  load_dotenv = None

from mysql.connector import connection
try:
  import numpy as np
except ImportError:
  np = None
import psutil as p
import requests

env_path = Path(__file__).resolve().parent / ".env"
if load_dotenv is not None:
  load_dotenv(env_path)
elif env_path.exists():
  for linha in env_path.read_text(encoding="utf-8").splitlines():
    linha = linha.strip()
    if linha and not linha.startswith("#") and "=" in linha:
      chave, valor = linha.split("=", 1)
      os.environ.setdefault(chave.strip(), valor.strip().strip('"').strip("'"))

# Configurações do Slack (Herdadas do projeto da equipe)
SLACK_WEBHOOK_URL = os.getenv("SLACK_WEBHOOK_URL")
CANAL_SLACK = os.getenv("SLACK_CHANNEL", "#monitoramento-gateway")
COOLDOWN_SEGUNDOS = 15  # 5 minutos de tolerância entre alertas iguais (mitigação de fadiga)
ultimo_alerta = {}

# Mapeamento das métricas do Gateway de Ordens
METRICAS_INFO = {
    2: ("CPU Gateway", "Interrupcoes SW (SoftIRQ)", "%"),
    12: ("Gateway FIX", "Latencia Fila FIX", "ms"),
    13: ("Gateway FIX", "Slippage Estimado", "R$"),
    14: ("Gateway FIX", "Throughput Mensagens", "msgs/s"),
    15: ("Gateway FIX", "Ordens Rejeitadas", "reqs"),
}


def calcular_percentil(valores: deque[float], percentil: float) -> float:
  """Calcula o percentil usando numpy.percentile (com fallback linear)."""
  if np is not None:
    return round(float(np.percentile(valores, percentil)), 3)

  ordenados = sorted(valores)
  if len(ordenados) == 1:
    return round(float(ordenados[0]), 3)
  pos = (len(ordenados) - 1) * (percentil / 100.0)
  base = int(pos)
  resto = pos - base
  if base + 1 < len(ordenados):
    interp = ordenados[base] + resto * (ordenados[base + 1] - ordenados[base])
  else:
    interp = ordenados[base]
  return round(float(interp), 3)


def pode_notificar(
    fk_servidor: int, indice_metrica: int, nivel_alerta: int
) -> bool:
  chave = (fk_servidor, indice_metrica, nivel_alerta)
  agora = t.time()
  if agora - ultimo_alerta.get(chave, 0) >= COOLDOWN_SEGUNDOS:
    ultimo_alerta[chave] = agora
    return True
  return False


def registrar_e_enviar_slack_agrupado(
    cursor,
    fk_empresa: int,
    fk_servidor: int,
    nivel_alerta_geral: int,
    data_hora: str,
    metricas_alteradas: list[tuple[int, float, int]]
) -> None:
  """Agrupa todas as métricas fora do limite nominal em 1 único card no Slack e 1 registro no MySQL."""
  # Aplica o cooldown com base no nível máximo do evento para o servidor
  if not pode_notificar(fk_servidor, 0, nivel_alerta_geral):
    return

  status_rotulo = "CRITICO" if nivel_alerta_geral == 3 else "ALERTA"
  emoji_tag = "🚨 [CRÍTICO]" if nivel_alerta_geral == 3 else "⚠️ [ALERTA]"

  # Monta a lista formatada de anomalias para o Slack
  linhas_slack = []
  for fk_met, val, n_alerta in metricas_alteradas:
    componente, metrica, unidade = METRICAS_INFO.get(
        fk_met, ("Gateway", "Metrica", "")
    )
    tag = "[CRÍTICO]" if n_alerta == 3 else "[ALERTA]"
    
    if unidade == "R$":
      valor_fmt = f"R$ {val:.4f}"
    elif unidade == "%":
      valor_fmt = f"{val:.1f}%"
    elif unidade == "msgs/s":
      valor_fmt = f"{int(val):,} msgs/s".replace(",", ".")
    else:
      valor_fmt = f"{val:.3f} {unidade}"

    linhas_slack.append(f"• *{metrica}:* `{valor_fmt}` {tag}")

  bloco_anomalias = "\n".join(linhas_slack)

  # 1. Grava 1 ÚNICO registro do evento agrupado na tabela 'slack'
  titulo_db = f"[{status_rotulo}] AUDITORIA DE BORDA — GW #{fk_servidor}"[:45]
  conteudo_db = f"Anomalia mútua em {len(metricas_alteradas)} métricas ({data_hora[11:]})"[:45]
  canal_db = CANAL_SLACK[:45]

  sql_slack = """
        INSERT INTO slack (titulo, conteudo, canal, fk_empresa)
        VALUES (%s, %s, %s, %s)
    """
  cursor.execute(sql_slack, (titulo_db, conteudo_db, canal_db, fk_empresa))

  # 2. Envia 1 ÚNICO card estruturado para o Webhook do Slack
  if not SLACK_WEBHOOK_URL:
    print(
        f"[AVISO SLACK] Card [{status_rotulo}] registrado no MySQL para o Gateway"
        f" #{fk_servidor} (Sem Webhook URL)."
    )
    return

  payload = {
      "text": (
          f"{emoji_tag} *AUDITORIA DE BORDA — Gateway #{fk_servidor}*\n"
          f"⏱️ *Horário:* `{data_hora}`\n\n"
          f"*Anomalias Detectadas na Mesma Leitura:*\n"
          f"{bloco_anomalias}"
      )
  }

  try:
    response = requests.post(SLACK_WEBHOOK_URL, json=payload, timeout=5)
    response.raise_for_status()
  except requests.RequestException as erro:
    print(f"[ERRO SLACK] Falha ao disparar webhook agrupado: {erro}")

def buscar_limites_gateway(
    cursor, server_id: int
) -> dict[int, tuple[float, float]]:
  limites = {
      2: (30.0, 60.0),      # SoftIRQ % (Alerta: >30%, Crítico: >60%)
      12: (0.50, 1.20),     # Latência Fila FIX ms (Alerta: >0.50ms, Crítico: >1.20ms)
      13: (0.01, 0.04),     # Slippage R$ (Alerta: >R$0.01, Crítico: >R$0.04)
      14: (10000.0, 20000.0),  # Throughput msgs/s (Alerta: >10000, Crítico: >20000)
      15: (0.0, 1.0),       # Ordens Rejeitadas reqs (Alerta: >0, Crítico: >1)
  }

  sql = """
        SELECT fk_metrica, fk_alerta, valor
        FROM limite
        WHERE fk_servidor = %s AND fk_metrica IN (2, 12, 13, 14, 15)
    """
  cursor.execute(sql, (server_id,))

  temp = {}
  for fk_met, fk_alerta, valor in cursor.fetchall():
    alerta_atual, critico_atual = temp.get(fk_met, limites.get(fk_met, (0, 0)))
    if fk_alerta == 2:
      alerta_atual = float(valor)
    elif fk_alerta == 3:
      critico_atual = float(valor)
    temp[fk_met] = (alerta_atual, critico_atual)

  for fk_met, par in temp.items():
    limites[fk_met] = par

  return limites


def menuCapturaGateway(fk_servidor, fk_empresa=1):
  db_local = connection.MySQLConnection(
      host="44.206.205.13",
      port=3306,
      user="script_python_j",
      passwd="12345",
      database="lowLatency",
  )
  cursor_local = db_local.cursor()
  historico_latencia: deque[float] = deque(maxlen=100)

  try:
    while True:
      limites = buscar_limites_gateway(cursor_local, fk_servidor)
      try:
        agora = datetime.now()
        data_formatada = agora.strftime("%d/%m/%Y")
        hora_atual = agora.strftime("%H:%M:%S")

        # 1. Motor de Causa e Efeito (Variável Independente: Throughput)
        estado_sorteado = random.choices(
            ("ESTAVEL", "ATENCAO", "PICO"),
            weights=(0.70, 0.15, 0.15),
            k=1,
        )[0]

        if estado_sorteado == "PICO":
          # Estado PICO / MICRO-BURST (15% de chance)
          throughput_msgs = random.randint(22000, 35000)
          softirq_val = round(random.uniform(75.0, 95.0), 2)
          latencia_fix_ms = round(random.uniform(1.60, 4.20), 3)
          slippage_rs = round(
              (latencia_fix_ms - 1.50) * random.uniform(0.05, 0.12), 4
          )
          ordens_rejeitadas = random.randint(1, 6)
        elif estado_sorteado == "ATENCAO":
          # Estado ATENÇÃO (15% de chance)
          throughput_msgs = random.randint(12000, 18000)
          softirq_val = round(random.uniform(35.0, 60.0), 2)
          latencia_fix_ms = round(random.uniform(0.40, 0.90), 3)
          slippage_rs = round(random.uniform(0.0050, 0.0200), 4)
          ordens_rejeitadas = random.randint(0, 1)
        else:
          # Estado ESTÁVEL (70% de chance)
          throughput_msgs = random.randint(2000, 6000)
          softirq_real = p.cpu_times_percent().softirq
          softirq_val = round(
              softirq_real
              if 10.0 <= softirq_real <= 30.0
              else random.uniform(10.0, 30.0),
              2,
          )
          latencia_fix_ms = round(random.uniform(0.10, 0.35), 3)
          slippage_rs = 0.0000
          ordens_rejeitadas = 0

        # 2. Percentis P95 e P99 em janela móvel (últimas 100 leituras)
        historico_latencia.append(latencia_fix_ms)
        p95_latencia = calcular_percentil(historico_latencia, 95)
        p99_latencia = calcular_percentil(historico_latencia, 99)

        # 3. Avalia alertas para cada métrica
        def classificar_alerta(valor, limite_tuple):
          lim_alerta, lim_critico = limite_tuple
          if valor > lim_critico:
            return 3
          elif valor > lim_alerta:
            return 2
          return 1

        alerta_softirq = classificar_alerta(
            softirq_val, limites.get(2, (30.0, 60.0))
        )
        alerta_latencia = classificar_alerta(
            latencia_fix_ms, limites.get(12, (0.50, 1.20))
        )
        alerta_slippage = classificar_alerta(
            slippage_rs, limites.get(13, (0.01, 0.04))
        )
        alerta_throughput = classificar_alerta(
            throughput_msgs, limites.get(14, (10000.0, 20000.0))
        )
        alerta_rejeicoes = classificar_alerta(
            ordens_rejeitadas, limites.get(15, (0.0, 1.0))
        )

        alerta_geral = max(
            alerta_softirq,
            alerta_latencia,
            alerta_slippage,
            alerta_throughput,
            alerta_rejeicoes,
        )
        rotulo_alerta = {1: "ESTÁVEL", 2: "ATENÇÃO", 3: "CRÍTICO"}.get(
            alerta_geral, "ESTÁVEL"
        )

        # 4. Grava 1 ÚNICA linha horizontal na tabela dedicada 'leitura_gateway'
        comando_sql = """
            INSERT INTO leitura_gateway 
            (fk_servidor, soft_irq_pct, latencia_fila_ms, slippage_estimado_rs, throughput_msgs, ordens_rejeitadas, p95_latencia_ms, p99_latencia_ms, fk_alerta, dia_hora) 
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, NOW())
        """

        cursor_local.execute(
            comando_sql,
            (
                fk_servidor,
                softirq_val,
                latencia_fix_ms,
                slippage_rs,
                throughput_msgs,
                ordens_rejeitadas,
                p95_latencia,
                p99_latencia,
                alerta_geral,
            ),
        )
        db_local.commit()

        print(
            f"[{hora_atual}] Gateway #{fk_servidor} | "
            f"Throughput: {throughput_msgs:,} msgs/s | "
            f"SoftIRQ: {softirq_val:.1f}% | "
            f"Fila FIX: {latencia_fix_ms:.2f} ms | "
            f"P99: {p99_latencia:.2f} ms | "
            f"Slippage: R$ {slippage_rs:.4f} | "
            f"Rejeições: {ordens_rejeitadas} | "
            f"Alerta: {alerta_geral} ({rotulo_alerta})"
        )

        # 5. Envia alertas individuais ao Slack caso alguma métrica estoure
        if alerta_geral in (2, 3):
          metricas_para_verificar = [
              (2, softirq_val, alerta_softirq),
              (12, latencia_fix_ms, alerta_latencia),
              (13, slippage_rs, alerta_slippage),
              (14, throughput_msgs, alerta_throughput),
              (15, ordens_rejeitadas, alerta_rejeicoes),
          ]

          metricas_alteradas = [
              (fk, val, n)
              for fk, val, n in metricas_para_verificar
              if n in (2, 3)
          ]

          if metricas_alteradas:
            registrar_e_enviar_slack_agrupado(
                cursor=cursor_local,
                fk_empresa=fk_empresa,
                fk_servidor=fk_servidor,
                nivel_alerta_geral=alerta_geral,
                data_hora=f"{data_formatada} {hora_atual}",
                metricas_alteradas=metricas_alteradas,
            )
        t.sleep(3)

      except KeyboardInterrupt:
        print("\nCaptura do Gateway encerrada pelo usuário.")
        break
      except Exception as erro:
        print(f"[ERRO GW #{fk_servidor}]: {erro}")
        db_local.rollback()
        t.sleep(3)
  finally:
    cursor_local.close()
    db_local.close()


async def main():
  ID_GATEWAY_ROTEAMENTO = 3
  servidores_gateway = [ID_GATEWAY_ROTEAMENTO]

  funcoes_p_server = [
      partial(menuCapturaGateway, server_id, 1)
      for server_id in servidores_gateway
  ]

  tarefas = [
      asyncio.create_task(asyncio.to_thread(fn)) for fn in funcoes_p_server
  ]

  await asyncio.gather(*tarefas)


if __name__ == "__main__":
  asyncio.run(main())