import argparse
from datetime import datetime
import os
from pathlib import Path
import sys

from dotenv import load_dotenv
from mysql.connector import connection

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)
from slack_sdk import WebClient
from slack_sdk.errors import SlackApiError

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

SERVER_ID = 3
CANAL_SLACK_PADRAO = os.getenv("SLACK_CHANNEL", "#novo-canal")


def formatar_reais(valor: float, casas: int = 4) -> str:
    formatado = f"{valor:,.{casas}f}"
    return "R$ " + formatado.replace(",", "X").replace(".", ",").replace("X", ".")


def conectar_mysql():
    return connection.MySQLConnection(
        host=os.getenv("DB_HOST", "44.206.205.13"),
        port=int(os.getenv("DB_PORT", "3306")),
        user=os.getenv("DB_USER", "script_python_j"),
        passwd=os.getenv("DB_PASSWORD", "12345"),
        database=os.getenv("DB_NAME", "lowLatency"),
    )


def buscar_dados_auditoria(server_id: int, data_ref: str) -> dict:
    db = conectar_mysql()
    cursor = db.cursor(dictionary=True)
    try:
        sql_resumo = """
            SELECT
                COUNT(*) AS total_leituras,
                COALESCE(AVG(latencia_fila_ms), 0) AS media_latencia,
                COALESCE(MAX(latencia_fila_ms), 0) AS pico_latencia,
                COALESCE(AVG(soft_irq_pct), 0) AS media_softirq,
                COALESCE(MAX(soft_irq_pct), 0) AS pico_softirq,
                COALESCE(AVG(slippage_estimado_rs), 0) AS media_slippage,
                COALESCE(MAX(slippage_estimado_rs), 0) AS pico_slippage,
                COALESCE(SUM(slippage_estimado_rs), 0) AS total_slippage,
                COALESCE(SUM(CASE WHEN fk_alerta = 2 THEN 1 ELSE 0 END), 0) AS qtd_alertas,
                COALESCE(SUM(CASE WHEN fk_alerta = 3 THEN 1 ELSE 0 END), 0) AS qtd_criticos
            FROM leitura_gateway
            WHERE fk_servidor = %s AND DATE(dia_hora) = %s
        """
        cursor.execute(sql_resumo, (server_id, data_ref))
        resumo = cursor.fetchone()

        sql_top5 = """
            SELECT
                dia_hora,
                latencia_fila_ms,
                soft_irq_pct,
                slippage_estimado_rs,
                fk_alerta
            FROM leitura_gateway
            WHERE fk_servidor = %s AND DATE(dia_hora) = %s
            ORDER BY slippage_estimado_rs DESC, latencia_fila_ms DESC
            LIMIT 5
        """
        cursor.execute(sql_top5, (server_id, data_ref))
        top5 = cursor.fetchall()
        for row in top5:
            dh = row.get("dia_hora")
            row["horario"] = (
                dh.strftime("%H:%M:%S")
                if hasattr(dh, "strftime")
                else str(dh)[-8:]
            )

        return {"resumo": resumo, "top5": top5}
    finally:
        cursor.close()
        db.close()


def gerar_parecer_tecnico(resumo: dict) -> tuple[str, str]:
    total = int(resumo["total_leituras"] or 0)
    qtd_criticos = int(resumo["qtd_criticos"] or 0)
    qtd_alertas = int(resumo["qtd_alertas"] or 0)
    pico_softirq = float(resumo["pico_softirq"] or 0.0)
    pico_latencia = float(resumo["pico_latencia"] or 0.0)
    total_slippage = float(resumo["total_slippage"] or 0.0)

    if total == 0:
        return (
            "SEM DADOS NA SESSÃO",
            "Não foram encontrados registros na tabela leitura_gateway para a data selecionada.",
        )

    if qtd_criticos > 0 or pico_softirq > 75.0 or pico_latencia > 1.50:
        return (
            "CRÍTICO — DEGRADAÇÃO POR MICRO-BURSTS",
            f"Microsurtos de SoftIRQ (pico de {pico_softirq:.1f}%) causaram {qtd_criticos} eventos críticos, "
            f"enfileiramento na porta FIX (pico de {pico_latencia:.3f} ms) e degradação de preço em "
            f"{formatar_reais(total_slippage, 2)}.",
        )

    if qtd_alertas > 0:
        return (
            "ATENÇÃO — OSCILAÇÃO MODERADA",
            f"Foram registrados {qtd_alertas} eventos de atenção, com latência máxima de {pico_latencia:.3f} ms "
            f"e SoftIRQ máximo de {pico_softirq:.1f}%, sem rompimento crítico sustentado do SLA.",
        )

    return (
        "ESTÁVEL — OPERAÇÃO NOMINAL",
        f"Operação dentro dos parâmetros ideais durante as {total} leituras, mantendo latência máxima de "
        f"{pico_latencia:.3f} ms e SoftIRQ de {pico_softirq:.1f}%.",
    )


def gerar_pdf_auditoria(
    dados: dict, server_id: int, data_ref: str, caminho_pdf: Path
) -> Path:
    caminho_pdf.parent.mkdir(parents=True, exist_ok=True)
    agora = datetime.now()
    data_br = datetime.strptime(data_ref, "%Y-%m-%d").strftime("%d/%m/%Y")
    hora_emissao = agora.strftime("%H:%M")

    resumo = dados["resumo"]
    top5 = dados["top5"]
    status_diag, texto_parecer = gerar_parecer_tecnico(resumo)

    doc = SimpleDocTemplate(
        str(caminho_pdf),
        pagesize=A4,
        leftMargin=16 * mm,
        rightMargin=16 * mm,
        topMargin=14 * mm,
        bottomMargin=14 * mm,
        title=f"Relatório de Auditoria Operacional - Gateway #{server_id}",
    )

    cor_primaria = colors.HexColor("#0F172A")
    cor_destaque = colors.HexColor("#0284C7")
    cor_fundo_claro = colors.HexColor("#F8FAFC")
    cor_borda = colors.HexColor("#CBD5E1")
    cor_texto = colors.HexColor("#1E293B")
    cor_texto_suave = colors.HexColor("#475569")
    cor_critico = colors.HexColor("#DC2626")
    cor_alerta = colors.HexColor("#D97706")
    cor_ok = colors.HexColor("#16A34A")

    styles = getSampleStyleSheet()
    estilo_marca = ParagraphStyle(
        "Marca",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=8.5,
        textColor=colors.HexColor("#38BDF8"),
        leading=11,
    )
    estilo_titulo = ParagraphStyle(
        "TituloExecutivo",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=13.5,
        textColor=colors.white,
        leading=17,
    )
    estilo_subtitulo = ParagraphStyle(
        "SubtituloExecutivo",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9,
        textColor=colors.HexColor("#CBD5E1"),
        leading=12,
    )
    estilo_secao = ParagraphStyle(
        "Secao",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=10.5,
        textColor=cor_primaria,
        spaceBefore=8,
        spaceAfter=5,
    )
    estilo_parecer_titulo = ParagraphStyle(
        "ParecerTitulo",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=9.5,
        textColor=cor_primaria,
        leading=13,
    )
    estilo_parecer = ParagraphStyle(
        "ParecerTexto",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9.2,
        textColor=cor_texto,
        leading=13.5,
    )
    estilo_rodape = ParagraphStyle(
        "Rodape",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=7.8,
        textColor=cor_texto_suave,
        alignment=TA_CENTER,
    )

    largura_util = A4[0] - 32 * mm
    elementos = []

    # Cabeçalho Executivo
    cabecalho_dados = [
        [Paragraph("LOWLATENCY INFRASTRUCTURE • AUDITORIA B3", estilo_marca)],
        [
            Paragraph(
                f"RELATÓRIO DE AUDITORIA OPERACIONAL — GATEWAY DE BORDA B3 (#{server_id})",
                estilo_titulo,
            )
        ],
        [
            Paragraph(
                f"Emissão Sob Demanda &nbsp;|&nbsp; Data: {data_br} - {hora_emissao} "
                f"&nbsp;|&nbsp; Leituras Analisadas: {int(resumo['total_leituras'] or 0)} "
                "&nbsp;|&nbsp; Status: <b>ATIVO</b>",
                estilo_subtitulo,
            )
        ],
    ]
    tabela_cabecalho = Table(cabecalho_dados, colWidths=[largura_util])
    tabela_cabecalho.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), cor_primaria),
            ("LEFTPADDING", (0, 0), (-1, -1), 14),
            ("RIGHTPADDING", (0, 0), (-1, -1), 14),
            ("TOPPADDING", (0, 0), (0, 0), 12),
            ("BOTTOMPADDING", (0, 0), (0, 0), 2),
            ("TOPPADDING", (0, 1), (0, 1), 2),
            ("BOTTOMPADDING", (0, 1), (0, 1), 4),
            ("TOPPADDING", (0, 2), (0, 2), 2),
            ("BOTTOMPADDING", (0, 2), (0, 2), 12),
            ("LINEBELOW", (0, -1), (-1, -1), 3, cor_destaque),
        ])
    )
    elementos.append(tabela_cabecalho)
    elementos.append(Spacer(1, 10))

    # 1. Resumo Executivo Diário (KPIs Consolidados)
    elementos.append(
        Paragraph("1. RESUMO EXECUTIVO DIÁRIO (KPIs CONSOLIDADOS)", estilo_secao)
    )

    kpi_dados = [
        [
            "Métrica Monitorada",
            "Média Diária",
            "Pico Máximo",
            "Incidentes / Impacto",
        ],
        [
            "Latência da Fila FIX",
            f"{float(resumo['media_latencia'] or 0):.3f} ms",
            f"{float(resumo['pico_latencia'] or 0):.3f} ms",
            f"{int(resumo['qtd_alertas'] or 0)} Alertas",
        ],
        [
            "Interrupções (SoftIRQ)",
            f"{float(resumo['media_softirq'] or 0):.1f}%",
            f"{float(resumo['pico_softirq'] or 0):.1f}%",
            f"{int(resumo['qtd_criticos'] or 0)} Críticos",
        ],
        [
            "Slippage Estimado",
            formatar_reais(float(resumo["media_slippage"] or 0), 4),
            formatar_reais(float(resumo["pico_slippage"] or 0), 4),
            f"{formatar_reais(float(resumo['total_slippage'] or 0), 2)} Total",
        ],
    ]

    tabela_kpi = Table(
        kpi_dados,
        colWidths=[
            largura_util * 0.34,
            largura_util * 0.21,
            largura_util * 0.21,
            largura_util * 0.24,
        ],
    )
    tabela_kpi.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E293B")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("FONTNAME", (0, 1), (0, -1), "Helvetica-Bold"),
            ("TEXTCOLOR", (0, 1), (-1, -1), cor_texto),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, cor_fundo_claro]),
            ("GRID", (0, 0), (-1, -1), 0.6, cor_borda),
            ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
            ("ALIGN", (0, 0), (0, -1), "LEFT"),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 10),
            ("RIGHTPADDING", (0, 0), (-1, -1), 10),
            ("TOPPADDING", (0, 0), (-1, -1), 7),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
        ])
    )
    elementos.append(tabela_kpi)
    elementos.append(Spacer(1, 12))

    # 2. Top 5 Incidentes de Maior Impacto Financeiro
    elementos.append(
        Paragraph(
            "2. TOP 5 INCIDENTES DE MAIOR IMPACTO FINANCEIRO (SLIPPAGE / LATÊNCIA)",
            estilo_secao,
        )
    )

    top5_dados = [[
        "Horário",
        "Latência FIX",
        "SoftIRQ",
        "Slippage Estimado",
        "Severidade",
    ]]
    severidade_cores = []

    if top5:
        for idx, row in enumerate(top5, start=1):
            alerta = int(row["fk_alerta"] or 1)
            if alerta == 3:
                sev_label, sev_cor = "CRÍTICO", cor_critico
            elif alerta == 2:
                sev_label, sev_cor = "ALERTA", cor_alerta
            else:
                sev_label, sev_cor = "ESTÁVEL", cor_ok

            top5_dados.append([
                str(row["horario"]),
                f"{float(row['latencia_fila_ms']):.3f} ms",
                f"{float(row['soft_irq_pct']):.1f}%",
                formatar_reais(float(row["slippage_estimado_rs"]), 4),
                sev_label,
            ])
            severidade_cores.append((idx, sev_cor))
    else:
        top5_dados.append(["--:--:--", "0.000 ms", "0.0%", "R$ 0,0000", "SEM DADOS"])

    tabela_top5 = Table(
        top5_dados,
        colWidths=[
            largura_util * 0.16,
            largura_util * 0.21,
            largura_util * 0.17,
            largura_util * 0.25,
            largura_util * 0.21,
        ],
    )
    estilo_top5 = [
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E293B")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("TEXTCOLOR", (0, 1), (-1, -1), cor_texto),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, cor_fundo_claro]),
        ("GRID", (0, 0), (-1, -1), 0.6, cor_borda),
        ("ALIGN", (0, 0), (0, -1), "CENTER"),
        ("ALIGN", (1, 0), (3, -1), "RIGHT"),
        ("ALIGN", (4, 0), (4, -1), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 9),
        ("RIGHTPADDING", (0, 0), (-1, -1), 9),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
    ]
    for linha_idx, cor_sev in severidade_cores:
        estilo_top5.append(("TEXTCOLOR", (4, linha_idx), (4, linha_idx), cor_sev))
        estilo_top5.append(("FONTNAME", (4, linha_idx), (4, linha_idx), "Helvetica-Bold"))

    tabela_top5.setStyle(TableStyle(estilo_top5))
    elementos.append(tabela_top5)
    elementos.append(Spacer(1, 14))

    # 3. Diagnóstico e Parecer Técnico
    elementos.append(
        Paragraph(
            "3. DIAGNÓSTICO E PARECER TÉCNICO DA INFRAESTRUTURA",
            estilo_secao,
        )
    )

    cor_diag = (
        cor_critico
        if "CRÍTICO" in status_diag
        else cor_alerta if "ATENÇÃO" in status_diag else cor_ok
    )
    caixa_parecer = Table(
        [
            [Paragraph(f"Diagnóstico: {status_diag}", estilo_parecer_titulo)],
            [Paragraph(f'"{texto_parecer}"', estilo_parecer)],
        ],
        colWidths=[largura_util],
    )
    caixa_parecer.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), cor_fundo_claro),
            ("BOX", (0, 0), (-1, -1), 0.6, cor_borda),
            ("LINEBEFORE", (0, 0), (0, -1), 4, cor_diag),
            ("LEFTPADDING", (0, 0), (-1, -1), 12),
            ("RIGHTPADDING", (0, 0), (-1, -1), 12),
            ("TOPPADDING", (0, 0), (0, 0), 9),
            ("BOTTOMPADDING", (0, 0), (0, 0), 3),
            ("TOPPADDING", (0, 1), (0, 1), 2),
            ("BOTTOMPADDING", (0, 1), (0, 1), 10),
        ])
    )
    elementos.append(caixa_parecer)
    elementos.append(Spacer(1, 18))

    elementos.append(
        Paragraph(
            f"Documento gerado automaticamente em {agora.strftime('%d/%m/%Y às %H:%M:%S')} "
            f"• Gateway de Ordens FIX B3 (Servidor #{server_id}) • Uso Interno de Auditoria",
            estilo_rodape,
        )
    )

    doc.build(elementos)
    return caminho_pdf


def resolver_canal_slack(client: WebClient, canal: str) -> str:
    if not canal.startswith("#"):
        return canal
    nome_alvo = canal.lstrip("#")
    try:
        resp = client.conversations_list(types="public_channel,private_channel", limit=200)
        for ch in resp.get("channels", []):
            if ch.get("name") == nome_alvo:
                return ch["id"]
    except SlackApiError:
        pass
    return canal


def enviar_pdf_slack(caminho_pdf: Path, server_id: int, data_ref: str) -> bool:
    bot_token = os.getenv("SLACK_BOT_TOKEN", "").strip('"').strip("'")
    canal_id = os.getenv("SLACK_CHANNEL", "").strip()

    if not bot_token or not bot_token.startswith("xoxb-"):
        print("[ERRO SLACK] Token do bot inválido no .env.")
        return False

    client = WebClient(token=bot_token)
    data_br = datetime.strptime(data_ref, "%Y-%m-%d").strftime("%d/%m/%Y")

    try:
        client.files_upload_v2(
            channel=canal_id,  # Deve receber 'C08ABC12345'
            file=str(caminho_pdf.resolve()),
            filename=caminho_pdf.name,
            title=f"Auditoria Gateway FIX #{server_id} — {data_br}",
            initial_comment=(
                f"📄 *Relatório Executivo de Auditoria — Gateway B3 (#{server_id})*\n"
                f"Data de referência: `{data_br}`"
            ),
        )
        print(f"[SLACK] Relatório em PDF enviado com sucesso!")
        return True
    except SlackApiError as erro:
        print(f"[ERRO SLACK] Falha ao enviar PDF via files_upload_v2: {erro.response['error']}")
        return False

def main():
    parser = argparse.ArgumentParser(
        description="Gera relatório PDF de auditoria do Gateway FIX e envia ao Slack via API."
    )
    parser.add_argument(
        "--data",
        default=datetime.now().strftime("%Y-%m-%d"),
        help="Data de referência no formato YYYY-MM-DD (padrão: hoje).",
    )
    parser.add_argument(
        "--servidor",
        type=int,
        default=SERVER_ID,
        help="ID do servidor Gateway (padrão: 3).",
    )
    args = parser.parse_args()

    print(f"1. Consultando banco de dados para o Servidor #{args.servidor} na data {args.data}...")
    dados = buscar_dados_auditoria(args.servidor, args.data)

    nome_arquivo = f"relatorio_gateway_{args.servidor}_{args.data}.pdf"
    caminho_pdf = BASE_DIR / "relatorios" / nome_arquivo

    print("2. Gerando arquivo PDF...")
    gerar_pdf_auditoria(dados, args.servidor, args.data, caminho_pdf)
    print(f"[OK] PDF gerado localmente em: {caminho_pdf}")

    print("3. Enviando anexo em PDF para o Slack...")
    enviar_pdf_slack(caminho_pdf, args.servidor, args.data)


if __name__ == "__main__":
    main()