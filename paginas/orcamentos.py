import streamlit as st
from supabase import create_client, Client
from fpdf import FPDF
import datetime
import re
import unicodedata

# ===================================================
# 🔌 CONEXÃO COM O BANCO DE DADOS SUPABASE
# ===================================================
url = st.secrets["supabase_url"]
key = st.secrets["supabase_key"]
supabase: Client = create_client(url, key)


# ===================================================
# 🛠️ FUNÇÕES AUXILIARES
# ===================================================
def limpar_latin1(texto):
    if not texto:
        return ""
    s = (
        str(texto)
        .replace("—", "-")
        .replace("–", "-")
        .replace("“", '"')
        .replace("”", '"')
        .replace("’", "'")
    )
    return unicodedata.normalize("NFKD", s).encode("latin-1", "ignore").decode("latin-1")


def formatar_telefone(num):
    if not num:
        return ""
    dig = re.sub(r"\D", "", str(num))
    if len(dig) == 11:
        return f"({dig[:2]}) {dig[2:7]}-{dig[7:]}"
    elif len(dig) == 10:
        return f"({dig[:2]}) {dig[2:6]}-{dig[6:]}"
    return str(num)


# ===================================================
# 🎨 CLASSE PERSONALIZADA PARA O LAYOUT DO PDF
# ===================================================
class PDF_Oficina(FPDF):
    def header(self):
        self.set_font("Arial", "B", 16)
        self.cell(0, 8, limpar_latin1("LAUD OFICINA MECANICA"), ln=True, align="C")

        self.set_font("Arial", "", 10)
        self.cell(
            0,
            5,
            limpar_latin1("Avenida Maria Antonia Camargo De Oliveira, n 3053 - Vila Ferroviaria"),
            ln=True,
            align="C",
        )
        self.cell(
            0,
            5,
            limpar_latin1("Telefone: (16) 98811-2234 | Email: contato@laud.com.br"),
            ln=True,
            align="C",
        )

        self.ln(4)
        self.line(10, self.get_y(), 200, self.get_y())
        self.ln(6)

    def footer(self):
        self.set_y(-15)
        self.set_font("Arial", "I", 8)
        self.cell(0, 10, limpar_latin1(f"Pagina {self.page_no()}"), align="C")


# ===================================================
# ⚙️ GERADOR DO PDF (FPDF)
# ===================================================
def gerar_pdf_orcamento_fpdf(nome, telefone, cpf, veiculo, lista_itens, total_geral):
    pdf = PDF_Oficina(orientation="P", unit="mm", format="A4")
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    pdf.set_font("Arial", "B", 14)
    data_atual = datetime.date.today().strftime("%d/%m/%Y")
    pdf.cell(0, 10, limpar_latin1(f"ORDEM DE SERVICO / ORCAMENTO - DATA: {data_atual}"), ln=True, align="L")
    pdf.ln(2)

    pdf.set_fill_color(240, 240, 240)
    pdf.set_font("Arial", "B", 11)
    pdf.cell(0, 6, limpar_latin1(" DADOS DO CLIENTE / PARCEIRO E DO VEICULO / CAMBIO"), ln=True, fill=True)

    pdf.set_font("Arial", "", 10)
    pdf.cell(0, 6, limpar_latin1(f"Cliente / Razao Social: {nome}"), ln=True)
    pdf.cell(0, 6, limpar_latin1(f"CPF / CNPJ: {cpf if cpf else 'Nao informado'}"), ln=True)
    pdf.cell(0, 6, limpar_latin1(f"Telefone: {formatar_telefone(telefone)}"), ln=True)
    pdf.cell(0, 6, limpar_latin1(f"Veiculo / Cambio: {veiculo}"), ln=True)
    pdf.ln(6)

    pdf.set_font("Arial", "B", 11)
    pdf.cell(85, 10, limpar_latin1("Descricao"), 1)
    pdf.cell(20, 10, limpar_latin1("Qtd"), 1, align="C")
    pdf.cell(40, 10, limpar_latin1("Val. Unitario"), 1, align="C")
    pdf.cell(45, 10, limpar_latin1("Total"), 1, align="C")
    pdf.ln(10)

    pdf.set_font("Arial", "", 11)
    for item in lista_itens:
        desc = limpar_latin1(item.get("descricao", ""))[:40]
        qtd = item.get("quantidade", 1)
        val_unit = float(item.get("valor_unitario", 0.0))
        subtotal = float(item.get("total", float(qtd) * val_unit))

        pdf.cell(85, 10, f" {desc}", 1)
        pdf.cell(20, 10, str(qtd), 1, align="C")
        pdf.cell(40, 10, f"R$ {val_unit:.2f}", 1, align="C")
        pdf.cell(45, 10, f"R$ {subtotal:.2f}", 1, align="C")
        pdf.ln(10)

    pdf.ln(2)
    pdf.set_font("Arial", "B", 12)
    pdf.cell(145, 10, limpar_latin1("TOTAL GERAL: "), align="R")
    pdf.cell(45, 10, f"R$ {total_geral:.2f}", 1, align="C", fill=True)
    pdf.ln(15)

    if pdf.get_y() > 230:
        pdf.add_page()

    pdf.set_font("Arial", "", 9)
    pdf.cell(
        0,
        5,
        limpar_latin1("Autorizo a realizacao dos servicos descritos acima e a aplicacao das pecas listadas."),
        ln=True,
        align="C",
    )
    pdf.ln(12)

    pdf.line(45, pdf.get_y(), 165, pdf.get_y())
    pdf.ln(2)
    pdf.set_font("Arial", "B", 10)
    pdf.cell(0, 5, limpar_latin1("Assinatura do Cliente / Responsavel"), ln=True, align="C")

    resultado_pdf = pdf.output(dest="S")
    if isinstance(resultado_pdf, str):
        return resultado_pdf.encode("latin-1", errors="ignore")
    return bytes(resultado_pdf)


# ===================================================
# 📦 BAIXA DE ESTOQUE AO SALVAR ORÇAMENTO
# ===================================================
def baixar_estoque_orcamento(lista_itens):
    for item in lista_itens:
        est_id = item.get("estoque_id")
        qtd_usada = int(item.get("quantidade", 0))
        if est_id and qtd_usada > 0:
            res = supabase.table("estoque").select("quantidade").eq("id", est_id).execute()
            if res.data:
                saldo_atual = int(res.data[0].get("quantidade", 0))
                novo_saldo = max(0, saldo_atual - qtd_usada)
                supabase.table("estoque").update({"quantidade": novo_saldo}).eq("id", est_id).execute()


# ===================================================
# 🖥️ INTERFACE DO USUÁRIO (STREAMLIT)
# ===================================================
st.title("📋 Gerenciador de Orçamentos")

aba_novo, aba_gerenciar = st.tabs(["🆕 Novo Orçamento", "🗂️ Gerenciar Orçamentos Salvos"])

# ---------------------------------------------------
# ABA 1: NOVO ORÇAMENTO (CRIAR / SALVAR)
# ---------------------------------------------------
with aba_novo:
    if "itens_orcamento" not in st.session_state:
        st.session_state.itens_orcamento = []

    campos_cli = ["nome_n", "cpf_n", "tel_n", "vei_n"]
    for k in campos_cli:
        if k not in st.session_state:
            st.session_state[k] = ""

    st.subheader("👤 Informações do Cliente / Parceiro")

    vincular_cliente = st.checkbox("🔗 Vincular a um registro já salvo na Oficina", key="vinculo_novo")

    if vincular_cliente:
        try:
            clientes_db = supabase.table("clientes").select("*").order("id", desc=True).execute().data or []
            if clientes_db:
                def formatar_opcao(c):
                    nome = c.get("nome_cliente") or "Sem nome"
                    veic = c.get("veiculo") or "Sem veiculo"
                    placa = c.get("placa") or ""
                    return f"{nome} | {veic} ({placa})" if placa else f"{nome} | {veic}"

                cli_sel = st.selectbox(
                    "Selecione o registro:",
                    options=clientes_db,
                    format_func=formatar_opcao,
                    key="select_cli_orc",
                )

                id_sel = cli_sel.get("id") if cli_sel else None
                if st.session_state.get("ultimo_cli_vinculado_id") != id_sel and cli_sel:
                    st.session_state["ultimo_cli_vinculado_id"] = id_sel
                    st.session_state["nome_n"] = cli_sel.get("nome_cliente") or ""
                    st.session_state["cpf_n"] = cli_sel.get("documento") or cli_sel.get("cpf") or ""
                    st.session_state["tel_n"] = cli_sel.get("telefone") or ""

                    v_mod = cli_sel.get("veiculo") or ""
                    v_placa = cli_sel.get("placa") or ""
                    st.session_state["vei_n"] = f"{v_mod} - Placa: {v_placa}" if (v_mod and v_placa) else v_mod
            else:
                st.info("Nenhum cliente ou entrada cadastrada na tabela 'clientes'.")
        except Exception as e:
            st.error(f"Erro ao carregar clientes: {e}")
    else:
        if st.session_state.get("ultimo_cli_vinculado_id") is not None:
            st.session_state["ultimo_cli_vinculado_id"] = None

    c1, c2 = st.columns(2)
    with c1:
        nome_cliente = st.text_input("Nome ou Razão Social", placeholder="Ex: João da Silva", key="nome_n")
        cpf_cliente = st.text_input("CPF ou CNPJ", placeholder="000.000.000-00 ou 00.000.000/0000-00", key="cpf_n")
    with c2:
        telefone_cliente = st.text_input("Telefone", placeholder="(16) 99721-0572", key="tel_n")
        veiculo_cliente = st.text_input("Veículo / Modelo do Câmbio", placeholder="Ex: Câmbio Crossfox", key="vei_n")

    st.divider()

    st.subheader("🛠️ Adicionar Peça do Estoque ou Serviço")

    pecas_estoque = []
    try:
        pecas_estoque = supabase.table("estoque").select("*").order("descricao").execute().data or []
    except Exception as e:
        st.warning(f"Não foi possível carregar o estoque agora: {e}")

    fonte_item = st.radio(
        "Origem do item:",
        ["Peça do Estoque", "Serviço / Item Avulso"],
        horizontal=True,
        key="fonte_item_n",
    )

    estoque_id_selecionado = None