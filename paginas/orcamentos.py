import datetime
import os
import sys
import tempfile
from fpdf import FPDF
import streamlit as st

RAIZ_PROJETO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if RAIZ_PROJETO not in sys.path:
    sys.path.insert(0, RAIZ_PROJETO)

from utils_oficina import (
    formatar_moeda_br,
    formatar_telefone,
    localizar_fontes_ttf,
    localizar_logo,
    obter_supabase,
    texto_seguro,
)

supabase = obter_supabase()


# ===================================================
# 🛠️ FUNÇÕES AUXILIARES DE DADOS E BANCO
# ===================================================
def limpar_rotulo_veiculo(texto_veiculo: str) -> str:
    txt = texto_seguro(texto_veiculo)
    if txt.lower().startswith("mudança:"):
        return f"Câmbio:{txt[8:]}".strip()
    if txt.lower().startswith("mudanca:"):
        return f"Câmbio:{txt[8:]}".strip()
    return txt


def obter_itens_orcamento(registro: dict) -> list:
    if not isinstance(registro, dict):
        return []
    bruto = registro.get("items")
    if bruto is None:
        bruto = registro.get("itens")
    if isinstance(bruto, list):
        return bruto
    return []


def obter_total_orcamento(registro: dict) -> float:
    if not isinstance(registro, dict):
        return 0.0
    val = registro.get("total")
    if val is None:
        val = registro.get("total_geral")
    try:
        return float(val or 0.0)
    except (TypeError, ValueError):
        return 0.0


def obter_proximo_numero_os(orcamentos_db: list) -> int:
    maior_id = 0
    for o in orcamentos_db or []:
        try:
            oid = int(o.get("id") or 0)
            if oid > maior_id:
                maior_id = oid
        except (TypeError, ValueError):
            continue
    return maior_id + 1


def encontrar_os_vinculada_ao_registro(orcamentos_db: list, cli_sel: dict) -> int | None:
    if not orcamentos_db or not cli_sel:
        return None

    reg_id = cli_sel.get("id")

    # 1. Prioridade máxima: vínculo exato pelo cliente_id
    if reg_id is not None:
        for orc in orcamentos_db:
            if orc.get("cliente_id") is not None and str(orc.get("cliente_id")) == str(reg_id):
                try:
                    return int(orc.get("id"))
                except (TypeError, ValueError):
                    pass

    # 2. Fallback para registros antigos sem cliente_id: exige veículo/placa compatível
    nome_cli = texto_seguro(cli_sel.get("nome_cliente")).lower()
    doc_cli = "".join(ch for ch in texto_seguro(cli_sel.get("documento") or cli_sel.get("cpf")) if ch.isdigit())
    tel_cli = "".join(ch for ch in texto_seguro(cli_sel.get("telefone")) if ch.isdigit())
    veic_cli = limpar_rotulo_veiculo(cli_sel.get("veiculo")).lower()
    placa_cli = texto_seguro(cli_sel.get("placa")).lower()

    for orc in orcamentos_db:
        if orc.get("cliente_id") is not None:
            continue
        oid = orc.get("id")
        if oid is None:
            continue
        nome_orc = texto_seguro(orc.get("cliente") or orc.get("nome_cliente")).lower()
        doc_orc = "".join(ch for ch in texto_seguro(orc.get("cpf_cliente")) if ch.isdigit())
        tel_orc = "".join(ch for ch in texto_seguro(orc.get("telefone") or orc.get("telefone_cliente")) if ch.isdigit())
        veic_orc = limpar_rotulo_veiculo(orc.get("veiculo") or orc.get("veiculo_cliente")).lower()

        match_pessoa = bool(
            (doc_cli and doc_orc and doc_cli == doc_orc)
            or (tel_cli and tel_orc and tel_cli == tel_orc)
            or (nome_cli and nome_orc and (nome_cli in nome_orc or nome_orc in nome_cli))
        )
        match_veic = bool(
            (veic_cli and veic_orc and (veic_cli in veic_orc or veic_orc in veic_cli))
            or (placa_cli and veic_orc and placa_cli in veic_orc)
        )

        if match_pessoa and match_veic:
            try:
                return int(oid)
            except (TypeError, ValueError):
                return None

    return None


def salvar_orcamento_supabase(dados_base: dict) -> bool:
    payload_principal = {
        "cliente": dados_base["cliente"],
        "cpf_cliente": dados_base["cpf_cliente"],
        "telefone": dados_base["telefone"],
        "veiculo": dados_base["veiculo"],
        "total": dados_base["total"],
        "items": dados_base["items"],
        "cliente_id": dados_base.get("cliente_id"),
    }

    try:
        supabase.table("orcamentos_salvos").insert(payload_principal).execute()
        return True
    except Exception as exc_principal:
        msg = str(exc_principal).lower()
        payload_alt = dict(payload_principal)
        if "cliente_id" in msg:
            payload_alt.pop("cliente_id", None)
        if "items" in msg:
            payload_alt.pop("items", None)
            payload_alt["itens"] = dados_base["items"]
        if "total" in msg and "total_geral" not in msg:
            payload_alt.pop("total", None)
            payload_alt["total_geral"] = dados_base["total"]
        try:
            supabase.table("orcamentos_salvos").insert(payload_alt).execute()
            return True
        except Exception:
            raise exc_principal


def atualizar_orcamento_supabase(id_orcamento, dados_base: dict) -> bool:
    payload_principal = {
        "cliente": dados_base["cliente"],
        "cpf_cliente": dados_base["cpf_cliente"],
        "telefone": dados_base["telefone"],
        "veiculo": dados_base["veiculo"],
        "total": dados_base["total"],
        "items": dados_base["items"],
    }
    if "cliente_id" in dados_base and dados_base["cliente_id"] is not None:
        payload_principal["cliente_id"] = dados_base["cliente_id"]

    try:
        supabase.table("orcamentos_salvos").update(payload_principal).eq("id", id_orcamento).execute()
        return True
    except Exception as exc_principal:
        msg = str(exc_principal).lower()
        payload_alt = dict(payload_principal)
        if "cliente_id" in msg:
            payload_alt.pop("cliente_id", None)
        if "items" in msg:
            payload_alt.pop("items", None)
            payload_alt["itens"] = dados_base["items"]
        if "total" in msg and "total_geral" not in msg:
            payload_alt.pop("total", None)
            payload_alt["total_geral"] = dados_base["total"]
        try:
            supabase.table("orcamentos_salvos").update(payload_alt).eq("id", id_orcamento).execute()
            return True
        except Exception:
            raise exc_principal


def agrupar_clientes_unicos(clientes_db: list) -> list:
    grupos = {}
    for c in clientes_db:
        nome = texto_seguro(c.get("nome_cliente"))
        doc = texto_seguro(c.get("documento") or c.get("cpf"))
        doc_dig = "".join(ch for ch in doc if ch.isdigit())
        chave = doc_dig if doc_dig else nome.lower()
        if not chave:
            chave = f"id_{c.get('id')}"

        if chave not in grupos:
            grupos[chave] = {
                "chave": chave,
                "nome_cliente": nome or "Sem nome",
                "documento": doc,
                "telefone": texto_seguro(c.get("telefone")),
                "total_entradas": 1,
                "ultimo_veiculo": limpar_rotulo_veiculo(c.get("veiculo")),
                "ultima_placa": texto_seguro(c.get("placa")),
            }
        else:
            grupos[chave]["total_entradas"] += 1
            if not grupos[chave]["telefone"] and c.get("telefone"):
                grupos[chave]["telefone"] = texto_seguro(c.get("telefone"))
            if not grupos[chave]["documento"] and doc:
                grupos[chave]["documento"] = doc
    return list(grupos.values())


# ===================================================
# 🎨 CLASSE PERSONALIZADA PARA O LAYOUT DO PDF
# ===================================================
class PDF_Oficina(FPDF):
    def __init__(self, logo_bytes=None, logo_ext=".png", observacao_rodape="", *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.logo_bytes = logo_bytes
        self.logo_ext = logo_ext if logo_ext.startswith(".") else f".{logo_ext}"
        self.observacao_rodape = observacao_rodape
        self.erro_logo = None
        self.fonte_familia = "Arial"
        self.usa_unicode = False
        fontes = localizar_fontes_ttf()
        if fontes:
            try:
                self.add_font("FonteBR", "", fontes["regular"], uni=True)
                self.add_font("FonteBR", "B", fontes["bold"], uni=True)
                self.add_font("FonteBR", "I", fontes["italic"], uni=True)
                self.fonte_familia = "FonteBR"
                self.usa_unicode = True
            except Exception:
                self.fonte_familia = "Arial"
                self.usa_unicode = False

    def txt(self, texto):
        s = str(texto or "")
        if self.usa_unicode:
            return s
        return s.encode("latin-1", errors="replace").decode("latin-1")

    def header(self):
        self.erro_logo = None
        temp_logo_path = None

        try:
            if self.logo_bytes:
                with tempfile.NamedTemporaryFile(delete=False, suffix=self.logo_ext) as tmp:
                    tmp.write(self.logo_bytes)
                    temp_logo_path = tmp.name
                self.image(temp_logo_path, x=10, y=8, w=28)
            else:
                logo_path = localizar_logo(__file__)
                if logo_path:
                    self.image(logo_path, x=10, y=8, w=28)
                else:
                    self.erro_logo = (
                        "Arquivo logo.png / logo.jpg não encontrado nas pastas do projeto "
                        "(você também pode enviar a imagem logo abaixo)."
                    )
        except Exception as exc:
            self.erro_logo = f"Falha ao inserir a logo no PDF: {exc}"
        finally:
            if temp_logo_path and os.path.isfile(temp_logo_path):
                try:
                    os.remove(temp_logo_path)
                except OSError:
                    pass

        self.set_font(self.fonte_familia, "B", 15)
        self.cell(0, 8, self.txt("LAUD OFICINA MECÂNICA"), ln=True, align="C")

        self.set_font(self.fonte_familia, "", 9.5)
        self.cell(
            0,
            5,
            self.txt("Avenida Maria Antonia Camargo De Oliveira, nº 3053 - Vila Ferroviária"),
            ln=True,
            align="C",
        )
        self.cell(
            0,
            5,
            self.txt("Telefone: (16) 98811-2234 | E-mail: contato@laud.com.br"),
            ln=True,
            align="C",
        )

        linha_y = max(self.get_y() + 3, 38)
        self.set_draw_color(180, 180, 180)
        self.line(10, linha_y, 200, linha_y)
        self.set_draw_color(0, 0, 0)
        self.set_y(linha_y + 5)

    def footer(self):
        self.set_y(-20)
        if self.observacao_rodape:
            self.set_font(self.fonte_familia, "I", 8)
            self.set_text_color(90, 90, 90)
            self.cell(0, 5, self.txt(self.observacao_rodape), ln=True, align="C")
            self.set_text_color(0, 0, 0)
        self.set_font(self.fonte_familia, "I", 8)
        self.cell(0, 8, self.txt(f"Página {self.page_no()}"), align="C")


# ===================================================
# ⚙️ GERADOR DO PDF (FPDF)
# ===================================================
def gerar_pdf_orcamento_fpdf(
    nome,
    telefone,
    cpf,
    veiculo,
    lista_itens,
    total_geral,
    logo_bytes=None,
    logo_ext=".png",
    numero_os=None,
    dias_validade=10,
):
    data_emissao = datetime.date.today()
    data_validade = data_emissao + datetime.timedelta(days=int(dias_validade or 10))
    obs_texto = (
        f"Orçamento válido até {data_validade.strftime('%d/%m/%Y')} ({int(dias_validade or 10)} dias). "
        "Valores sujeitos a disponibilidade de peças."
    )

    pdf = PDF_Oficina(
        logo_bytes=logo_bytes,
        logo_ext=logo_ext,
        observacao_rodape=obs_texto,
        orientation="P",
        unit="mm",
        format="A4",
    )
    pdf.set_auto_page_break(auto=True, margin=22)
    pdf.add_page()

    if getattr(pdf, "erro_logo", None):
        st.warning(f"Aviso da logo no PDF: {pdf.erro_logo}")

    num_fmt = str(numero_os).strip() if numero_os is not None and str(numero_os).strip() != "" else ""
    titulo_doc = (
        f"ORDEM DE SERVIÇO / ORÇAMENTO Nº {num_fmt}"
        if num_fmt
        else "ORDEM DE SERVIÇO / ORÇAMENTO"
    )
    pdf.set_font(pdf.fonte_familia, "B", 13.5)
    pdf.cell(125, 9, pdf.txt(titulo_doc), align="L")
    pdf.set_font(pdf.fonte_familia, "", 9.5)
    pdf.cell(65, 9, pdf.txt(f"Data: {data_emissao.strftime('%d/%m/%Y')}"), ln=True, align="R")

    pdf.set_font(pdf.fonte_familia, "", 9)
    pdf.set_text_color(95, 95, 95)
    pdf.cell(0, 5, pdf.txt(f"Validade: {data_validade.strftime('%d/%m/%Y')}"), ln=True, align="R")
    pdf.set_text_color(0, 0, 0)
    pdf.ln(3)

    pdf.set_font(pdf.fonte_familia, "B", 11.5)
    pdf.cell(0, 7, pdf.txt("DADOS DO CLIENTE"), ln=True)

    y_box_ini = pdf.get_y()
    pdf.set_font(pdf.fonte_familia, "", 10)
    pdf.cell(0, 6, pdf.txt(f"  Cliente / Razão Social: {nome or 'Não informado'}"), ln=True)
    pdf.cell(0, 6, pdf.txt(f"  CPF / CNPJ: {cpf if cpf else 'Não informado'}"), ln=True)
    pdf.cell(0, 6, pdf.txt(f"  Telefone: {formatar_telefone(telefone) or 'Não informado'}"), ln=True)
    pdf.cell(0, 6, pdf.txt(f"  Veículo / Câmbio: {limpar_rotulo_veiculo(veiculo) or 'Não informado'}"), ln=True)
    y_box_fim = pdf.get_y() + 1

    pdf.set_draw_color(210, 210, 210)
    pdf.rect(10, y_box_ini - 1, 190, (y_box_fim - y_box_ini) + 2)
    pdf.set_draw_color(0, 0, 0)
    pdf.set_y(y_box_fim + 5)

    pdf.set_fill_color(230, 230, 230)
    pdf.set_font(pdf.fonte_familia, "B", 11.5)
    pdf.cell(85, 11, pdf.txt(" Descrição"), 1, fill=True)
    pdf.cell(20, 11, pdf.txt("Qtd"), 1, align="C", fill=True)
    pdf.cell(40, 11, pdf.txt("Val. Unitário"), 1, align="C", fill=True)
    pdf.cell(45, 11, pdf.txt("Total"), 1, align="C", fill=True)
    pdf.ln(11)

    pdf.set_font(pdf.fonte_familia, "", 9.5)
    for item in lista_itens:
        desc = pdf.txt(item.get("descricao", ""))[:46]
        qtd = item.get("quantidade", 1)
        val_unit = float(item.get("valor_unitario") or item.get("valor") or 0.0)
        subtotal = float(item.get("total") if item.get("total") is not None else float(qtd) * val_unit)

        pdf.cell(85, 9, pdf.txt(f" {desc}"), 1)
        pdf.cell(20, 9, pdf.txt(str(qtd)), 1, align="C")
        pdf.cell(40, 9, pdf.txt(formatar_moeda_br(val_unit)), 1, align="C")
        pdf.cell(45, 9, pdf.txt(formatar_moeda_br(subtotal)), 1, align="C")
        pdf.ln(9)

    pdf.ln(3)
    pdf.set_fill_color(240, 240, 240)
    pdf.set_font(pdf.fonte_familia, "B", 11.5)
    pdf.cell(145, 10, pdf.txt("TOTAL GERAL: "), align="R")
    pdf.cell(45, 10, pdf.txt(formatar_moeda_br(total_geral)), 1, align="C", fill=True)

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

orcamentos_cache = []
try:
    orcamentos_cache = supabase.table("orcamentos_salvos").select("*").order("id", desc=True).execute().data or []
except Exception:
    orcamentos_cache = []

proximo_os_sugerido = obter_proximo_numero_os(orcamentos_cache)

aba_novo, aba_gerenciar = st.tabs(["🆕 Novo Orçamento", "🗂️ Gerenciar Orçamentos Salvos"])

# ---------------------------------------------------
# ABA 1: NOVO ORÇAMENTO (CRIAR / SALVAR)
# ---------------------------------------------------
with aba_novo:
    if "itens_orcamento" not in st.session_state:
        st.session_state.itens_orcamento = []

    if "logo_upload_bytes" not in st.session_state:
        st.session_state.logo_upload_bytes = None
    if "logo_upload_ext" not in st.session_state:
        st.session_state.logo_upload_ext = ".png"

    if "cliente_id_vinculado_novo" not in st.session_state:
        st.session_state["cliente_id_vinculado_novo"] = None

    campos_cli = ["nome_n", "cpf_n", "tel_n", "vei_n"]
    for k in campos_cli:
        if k not in st.session_state:
            st.session_state[k] = ""

    if "num_os_novo" not in st.session_state:
        st.session_state["num_os_novo"] = int(proximo_os_sugerido)

    st.subheader("👤 Informações do Cliente / Parceiro")

    vincular_cliente = st.checkbox("🔗 Vincular a um registro já salvo na Oficina", key="vinculo_novo")

    if vincular_cliente:
        try:
            clientes_db = supabase.table("clientes").select("*").order("id", desc=True).execute().data or []
            if clientes_db:
                modo_vinculo = st.radio(
                    "Como deseja selecionar?",
                    ["Todos os registros (veículo / câmbio)", "Agrupado por Cliente / Oficina (sem duplicar)"],
                    horizontal=True,
                    key="modo_vinculo_cli",
                )

                if modo_vinculo.startswith("Agrupado"):
                    clientes_agrupados = agrupar_clientes_unicos(clientes_db)

                    def fmt_grupo(g):
                        qtd_e = g["total_entradas"]
                        rotulo_e = "1 entrada" if qtd_e == 1 else f"{qtd_e} entradas"
                        doc_txt = f" | {g['documento']}" if g["documento"] else ""
                        return f"{g['nome_cliente']}{doc_txt} ({rotulo_e})"

                    grupo_sel = st.selectbox(
                        "Selecione o Cliente / Oficina:",
                        options=clientes_agrupados,
                        format_func=fmt_grupo,
                        key="select_grupo_cli_orc",
                    )

                    chave_sel = f"grupo_{grupo_sel['chave']}" if grupo_sel else None
                    if st.session_state.get("ultimo_cli_vinculado_id") != chave_sel and grupo_sel:
                        st.session_state["ultimo_cli_vinculado_id"] = chave_sel
                        st.session_state["cliente_id_vinculado_novo"] = None
                        st.session_state["nome_n"] = grupo_sel.get("nome_cliente") or ""
                        st.session_state["cpf_n"] = grupo_sel.get("documento") or ""
                        st.session_state["tel_n"] = grupo_sel.get("telefone") or ""
                        st.session_state["num_os_novo"] = int(proximo_os_sugerido)
                else:
                    def formatar_opcao(c):
                        reg_c_id = c.get("id")
                        nome = texto_seguro(c.get("nome_cliente")) or "Sem nome"
                        veic = limpar_rotulo_veiculo(c.get("veiculo")) or "Sem veículo"
                        placa = texto_seguro(c.get("placa"))
                        os_vinculada = encontrar_os_vinculada_ao_registro(orcamentos_cache, c)
                        os_tag = f" [OS #{os_vinculada}]" if os_vinculada else ""
                        base = f"#{reg_c_id} | {nome} | {veic} ({placa})" if placa else f"#{reg_c_id} | {nome} | {veic}"
                        return f"{base}{os_tag}"

                    cli_sel = st.selectbox(
                        "Selecione o registro (carro ou câmbio):",
                        options=clientes_db,
                        format_func=formatar_opcao,
                        key="select_cli_orc",
                    )

                    id_sel = f"reg_{cli_sel.get('id')}" if cli_sel else None
                    if st.session_state.get("ultimo_cli_vinculado_id") != id_sel and cli_sel:
                        st.session_state["ultimo_cli_vinculado_id"] = id_sel
                        st.session_state["cliente_id_vinculado_novo"] = cli_sel.get("id")
                        st.session_state["nome_n"] = texto_seguro(cli_sel.get("nome_cliente"))
                        st.session_state["cpf_n"] = texto_seguro(cli_sel.get("documento") or cli_sel.get("cpf"))
                        st.session_state["tel_n"] = texto_seguro(cli_sel.get("telefone"))

                        v_mod = limpar_rotulo_veiculo(cli_sel.get("veiculo"))
                        v_placa = texto_seguro(cli_sel.get("placa"))
                        st.session_state["vei_n"] = f"{v_mod} - Placa: {v_placa}" if (v_mod and v_placa) else v_mod

                        os_existente = encontrar_os_vinculada_ao_registro(orcamentos_cache, cli_sel)
                        st.session_state["num_os_novo"] = int(os_existente or proximo_os_sugerido)

                    if st.session_state.get("cliente_id_vinculado_novo"):
                        st.caption(
                            f"🔗 Vinculado exatamente ao registro **#{st.session_state['cliente_id_vinculado_novo']}** do pátio."
                        )
            else:
                st.info("Nenhum cliente ou entrada cadastrada na tabela 'clientes'.")
        except Exception as e:
            st.error(f"Erro ao carregar clientes: {e}")
    else:
        if st.session_state.get("ultimo_cli_vinculado_id") is not None:
            st.session_state["ultimo_cli_vinculado_id"] = None
        if st.session_state.get("cliente_id_vinculado_novo") is not None:
            st.session_state["cliente_id_vinculado_novo"] = None

    c1, c2 = st.columns(2)
    with c1:
        nome_cliente = st.text_input("Nome ou Razão Social", placeholder="Ex: João da Silva", key="nome_n")
        cpf_cliente = st.text_input("CPF ou CNPJ", placeholder="000.000.000-00 ou 00.000.000/0000-00", key="cpf_n")
    with c2:
        telefone_cliente = st.text_input("Telefone", placeholder="(16) 99721-0572", key="tel_n")
        veiculo_cliente = st.text_input("Veículo / Modelo do Câmbio", placeholder="Ex: Câmbio Crossfox", key="vei_n")

    st.divider()

    st.subheader("🛠️ Adicionar Peça do Estoque ou Serviço / Item Avulso")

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
    desc_sugerida = ""
    saldo_disponivel = None

    if fonte_item == "Peça do Estoque":
        if pecas_estoque:
            filtro_peca = st.text_input(
                "🔍 Filtrar peça por descrição, código original ou marca:",
                placeholder="Digite para filtrar (ex: solenoide, filtro, ZF, AL4)...",
                key="filtro_peca_orc",
            ).strip().lower()

            if filtro_peca:
                pecas_filtradas = [
                    p for p in pecas_estoque
                    if filtro_peca in texto_seguro(p.get("descricao")).lower()
                    or filtro_peca in texto_seguro(p.get("codigo_original")).lower()
                    or filtro_peca in texto_seguro(p.get("marca")).lower()
                ]
            else:
                pecas_filtradas = pecas_estoque

            if pecas_filtradas:
                def fmt_peca(p):
                    cod = texto_seguro(p.get("codigo_original"))
                    cod_txt = f" [{cod}]" if cod else ""
                    return (
                        f"{texto_seguro(p.get('descricao')) or 'Sem descrição'}{cod_txt} | "
                        f"Saldo: {p.get('quantidade', 0)} un | "
                        f"Prat. {p.get('Prateleira', '-')}/{p.get('Fileira', '-')}"
                    )

                peca_sel = st.selectbox(
                    "Selecione a peça no estoque:",
                    options=pecas_filtradas,
                    format_func=fmt_peca,
                    key="sel_peca_n",
                )
                if peca_sel:
                    estoque_id_selecionado = peca_sel.get("id")
                    desc_sugerida = texto_seguro(peca_sel.get("descricao"))
                    saldo_disponivel = int(peca_sel.get("quantidade", 0))
                    st.caption(f"Saldo atual em estoque: **{saldo_disponivel} unidade(s)**")
            else:
                st.info("Nenhuma peça encontrada com esse filtro.")
        else:
            st.info("Nenhuma peça encontrada no estoque. Você ainda pode preencher os campos abaixo.")

    col_desc, col_qtd, col_val = st.columns([3, 1, 1])
    with col_desc:
        nova_descricao = st.text_input(
            "Descrição da Peça ou Serviço / Avulso",
            value=desc_sugerida if fonte_item == "Peça do Estoque" else "",
            key="desc_n",
        )
    with col_qtd:
        nova_qtd = st.number_input("Quantidade", min_value=1, value=1, step=1, key="qtd_n")
    with col_val:
        novo_valor = st.number_input("Valor Unitário (R$)", min_value=0.0, value=0.0, step=5.0, key="val_n")

    if st.button("➕ Incluir Item na Lista", key="btn_add_n"):
        if not nova_descricao.strip():
            st.warning("Por favor, digite uma descrição válida antes de adicionar.")
        elif fonte_item == "Peça do Estoque" and saldo_disponivel is not None and nova_qtd > saldo_disponivel:
            st.error(f"Quantidade solicitada ({nova_qtd}) maior que o saldo em estoque ({saldo_disponivel}).")
        else:
            st.session_state.itens_orcamento.append({
                "estoque_id": estoque_id_selecionado if fonte_item == "Peça do Estoque" else None,
                "descricao": nova_descricao.strip(),
                "quantidade": int(nova_qtd),
                "valor_unitario": float(novo_valor),
                "total": float(nova_qtd) * float(novo_valor),
            })
            st.success(f"'{nova_descricao.strip()}' adicionado com sucesso!")
            st.rerun()

    if st.session_state.itens_orcamento:
        st.subheader("🛒 Itens Selecionados")
        total_geral_calculado = 0.0

        for idx, item in enumerate(st.session_state.itens_orcamento):
            sub = float(item["quantidade"]) * float(item["valor_unitario"])
            total_geral_calculado += sub
            tag_est = " [Estoque]" if item.get("estoque_id") else " [Serviço / Avulso]"

            c_t, c_rm = st.columns([5, 1])
            c_t.text(
                f"{item['quantidade']}x - {item['descricao']}{tag_est} - "
                f"{formatar_moeda_br(item['valor_unitario'])} (Total: {formatar_moeda_br(sub)})"
            )
            if c_rm.button("✖", key=f"rm_item_n_{idx}"):
                st.session_state.itens_orcamento.pop(idx)
                st.rerun()

        st.markdown(f"### **Valor Total Acumulado: {formatar_moeda_br(total_geral_calculado)}**")

        if st.button("🗑️ Limpar Lista de Itens", key="btn_limpar_n"):
            st.session_state.itens_orcamento = []
            st.rerun()

        st.divider()

        st.subheader("💾 Ações do Orçamento e PDF")
        c_cfg1, c_cfg2, c_cfg3 = st.columns(3)
        with c_cfg1:
            numero_os_novo = st.number_input(
                "Número da OS / Orçamento",
                min_value=1,
                step=1,
                key="num_os_novo",
            )
        with c_cfg2:
            validade_dias_novo = st.number_input(
                "Validade do orçamento (dias)",
                min_value=1,
                max_value=90,
                value=10,
                step=1,
                key="validade_dias_novo",
            )
        with c_cfg3:
            dar_baixa_ao_salvar = st.checkbox(
                "📉 Baixa automática no estoque ao gravar",
                value=True,
                key="baixa_estoque_novo",
            )

        logo_upload = st.file_uploader(
            "🖼️ Logo para o PDF (opcional, caso não encontre automaticamente na pasta)",
            type=["png", "jpg", "jpeg"],
            key="uploader_logo_pdf",
        )
        if logo_upload is not None:
            st.session_state.logo_upload_bytes = logo_upload.getvalue()
            ext_arq = os.path.splitext(logo_upload.name)[1].lower()
            st.session_state.logo_upload_ext = ext_arq if ext_arq in (".png", ".jpg", ".jpeg") else ".png"

        c_salvar, c_pdf = st.columns(2)

        with c_salvar:
            if st.button("💾 Gravar Orçamento no Banco de Dados", key="btn_salvar_db"):
                if not nome_cliente.strip():
                    st.error("Preencha o Nome ou Razão Social antes de gravar.")
                else:
                    try:
                        if dar_baixa_ao_salvar:
                            baixar_estoque_orcamento(st.session_state.itens_orcamento)

                        itens_limpos = [
                            {
                                "descricao": it["descricao"],
                                "quantidade": int(it["quantidade"]),
                                "valor_unitario": float(it["valor_unitario"]),
                                "total": float(it["quantidade"]) * float(it["valor_unitario"]),
                            }
                            for it in st.session_state.itens_orcamento
                        ]

                        dados_orcamento = {
                            "cliente": nome_cliente.strip(),
                            "cpf_cliente": cpf_cliente.strip() if cpf_cliente.strip() else None,
                            "telefone": telefone_cliente.strip() if telefone_cliente.strip() else None,
                            "veiculo": limpar_rotulo_veiculo(veiculo_cliente) if veiculo_cliente.strip() else None,
                            "items": itens_limpos,
                            "total": float(total_geral_calculado),
                            "cliente_id": st.session_state.get("cliente_id_vinculado_novo"),
                        }
                        salvar_orcamento_supabase(dados_orcamento)
                        st.session_state.itens_orcamento = []
                        st.success("✔️ Orçamento gravado com sucesso no banco de dados!")
                        st.rerun()
                    except Exception as error:
                        st.error(f"Erro ao salvar orçamento: {error}")

        with c_pdf:
            pdf_bytes = gerar_pdf_orcamento_fpdf(
                nome=nome_cliente,
                telefone=telefone_cliente,
                cpf=cpf_cliente,
                veiculo=veiculo_cliente,
                lista_itens=st.session_state.itens_orcamento,
                total_geral=total_geral_calculado,
                logo_bytes=st.session_state.logo_upload_bytes,
                logo_ext=st.session_state.logo_upload_ext,
                numero_os=numero_os_novo,
                dias_validade=validade_dias_novo,
            )
            nome_arq = (nome_cliente or "Cliente").strip().replace(" ", "_")
            st.download_button(
                label="📥 Baixar Ordem de Serviço (PDF)",
                data=pdf_bytes,
                file_name=f"OS_{numero_os_novo}_{nome_arq}_{datetime.date.today()}.pdf",
                mime="application/pdf",
                key="btn_pdf_n",
            )
    else:
        st.info("Adicione pelo menos um item acima para habilitar as ações de salvar ou baixar PDF.")


# ---------------------------------------------------
# ABA 2: GERENCIAR ORÇAMENTOS (VISUALIZAR, EDITAR, EXCLUIR)
# ---------------------------------------------------
with aba_gerenciar:
    st.subheader("🗂️ Modificar ou Excluir Orçamentos Gravados")

    try:
        orcamentos_db = orcamentos_cache

        if orcamentos_db:
            def formatar_orcamento_opcao(o):
                id_o = o.get("id")
                nome = texto_seguro(o.get("cliente") or o.get("nome_cliente")) or "Sem Nome"
                veiculo = limpar_rotulo_veiculo(o.get("veiculo") or o.get("veiculo_cliente")) or "Sem Veículo"
                total = obter_total_orcamento(o)
                return f"OS #{id_o} - {nome} | {veiculo} ({formatar_moeda_br(total)})"

            orcamento_selecionado = st.selectbox(
                "Selecione o Orçamento para Modificar ou Excluir:",
                options=orcamentos_db,
                format_func=formatar_orcamento_opcao,
                key="select_orc_gerenciar",
            )

            if orcamento_selecionado:
                id_orcamento = orcamento_selecionado.get("id")

                if st.session_state.get("edit_id") != id_orcamento:
                    st.session_state.edit_id = id_orcamento
                    st.session_state.itens_edicao = list(obter_itens_orcamento(orcamento_selecionado))

                st.markdown(f"### ⚙️ Editando Cadastro da OS #{id_orcamento}")

                col_e1, col_e2 = st.columns(2)
                with col_e1:
                    edit_nome = st.text_input(
                        "Nome ou Razão Social",
                        value=texto_seguro(orcamento_selecionado.get("cliente") or orcamento_selecionado.get("nome_cliente")),
                        key="edit_nome_f",
                    )
                    edit_cpf = st.text_input(
                        "CPF ou CNPJ",
                        value=texto_seguro(orcamento_selecionado.get("cpf_cliente")),
                        key="edit_cpf_f",
                    )
                with col_e2:
                    edit_telefone = st.text_input(
                        "Telefone",
                        value=texto_seguro(orcamento_selecionado.get("telefone") or orcamento_selecionado.get("telefone_cliente")),
                        key="edit_tel_f",
                    )
                    edit_veiculo = st.text_input(
                        "Veículo / Modelo do Câmbio",
                        value=limpar_rotulo_veiculo(orcamento_selecionado.get("veiculo") or orcamento_selecionado.get("veiculo_cliente")),
                        key="edit_vei_f",
                    )

                st.write("#### 🛠️ Itens do Orçamento")

                col_col_d, col_col_q, col_col_v = st.columns([3, 1, 1])
                with col_col_d:
                    add_edit_desc = st.text_input("Adicionar nova peça / serviço:", key="add_edit_desc_f")
                with col_col_q:
                    add_edit_qtd = st.number_input("Qtd:", min_value=1, value=1, step=1, key="add_edit_qtd_f")
                with col_col_v:
                    add_edit_val = st.number_input("Valor Unitário:", min_value=0.0, value=0.0, step=5.0, key="add_edit_val_f")

                if st.button("➕ Adicionar Item à Edição", key="btn_add_edit"):
                    if add_edit_desc.strip():
                        st.session_state.itens_edicao.append({
                            "descricao": add_edit_desc.strip(),
                            "quantidade": int(add_edit_qtd),
                            "valor_unitario": float(add_edit_val),
                            "total": float(add_edit_qtd) * float(add_edit_val),
                        })
                        st.success("Item adicionado à lista de alteração!")
                        st.rerun()

                total_edicao_calculado = 0.0
                st.write("**Lista Atual de Itens:**")

                for idx, item in enumerate(st.session_state.itens_edicao):
                    qtd_it = int(item.get("quantidade", 1))
                    val_it = float(item.get("valor_unitario") or item.get("valor") or 0.0)
                    sub_total = float(item.get("total") if item.get("total") is not None else qtd_it * val_it)
                    total_edicao_calculado += sub_total

                    c_text, c_btn = st.columns([4, 1])
                    c_text.text(
                        f"- {qtd_it}x {item.get('descricao')} | "
                        f"{formatar_moeda_br(val_it)} "
                        f"(Total: {formatar_moeda_br(sub_total)})"
                    )
                    if c_btn.button("❌ Remover", key=f"del_item_edit_{idx}"):
                        st.session_state.itens_edicao.pop(idx)
                        st.rerun()

                st.markdown(f"#### **Novo Total Calculado: {formatar_moeda_br(total_edicao_calculado)}**")
                st.divider()

                c_atualizar, c_excluir, c_pdf_e = st.columns(3)

                with c_atualizar:
                    if st.button("🔄 Gravar Alterações (Modificar)", key="btn_update_db"):
                        try:
                            itens_atualizados = [
                                {
                                    "descricao": texto_seguro(it.get("descricao")),
                                    "quantidade": int(it.get("quantidade", 1)),
                                    "valor_unitario": float(it.get("valor_unitario") or it.get("valor") or 0.0),
                                    "total": float(
                                        it.get("total")
                                        if it.get("total") is not None
                                        else int(it.get("quantidade", 1))
                                        * float(it.get("valor_unitario") or it.get("valor") or 0.0)
                                    ),
                                }
                                for it in st.session_state.itens_edicao
                            ]
                            dados_atualizados = {
                                "cliente": edit_nome.strip(),
                                "cpf_cliente": edit_cpf.strip() if edit_cpf.strip() else None,
                                "telefone": edit_telefone.strip() if edit_telefone.strip() else None,
                                "veiculo": limpar_rotulo_veiculo(edit_veiculo) if edit_veiculo.strip() else None,
                                "items": itens_atualizados,
                                "total": float(total_edicao_calculado),
                                "cliente_id": orcamento_selecionado.get("cliente_id"),
                            }
                            atualizar_orcamento_supabase(id_orcamento, dados_atualizados)
                            st.success(f"✔️ Orçamento da OS #{id_orcamento} foi ATUALIZADO com sucesso!")
                            st.rerun()
                        except Exception as error:
                            st.error(f"Erro ao modificar orçamento: {error}")

                with c_excluir:
                    if st.button("🗑️ Excluir Orçamento Definitivamente", key="btn_delete_db"):
                        try:
                            supabase.table("orcamentos_salvos").delete().eq("id", id_orcamento).execute()
                            st.session_state.pop("itens_edicao", None)
                            st.session_state.pop("edit_id", None)
                            st.warning(f"🗑️ Orçamento da OS #{id_orcamento} foi EXCLUÍDO permanentemente!")
                            st.rerun()
                        except Exception as error:
                            st.error(f"Erro ao excluir orçamento: {error}")

                with c_pdf_e:
                    pdf_bytes_e = gerar_pdf_orcamento_fpdf(
                        nome=edit_nome,
                        telefone=edit_telefone,
                        cpf=edit_cpf,
                        veiculo=edit_veiculo,
                        lista_itens=st.session_state.itens_edicao,
                        total_geral=total_edicao_calculado,
                        logo_bytes=st.session_state.logo_upload_bytes,
                        logo_ext=st.session_state.logo_upload_ext,
                        numero_os=id_orcamento,
                    )
                    st.download_button(
                        label="📥 Baixar PDF Atualizado",
                        data=pdf_bytes_e,
                        file_name=f"OS_Atualizada_{id_orcamento}.pdf",
                        mime="application/pdf",
                        key="btn_pdf_e_download",
                    )
        else:
            st.info("Nenhum orçamento salvo foi encontrado no banco de dados.")
    except Exception as e:
        st.error(f"Erro ao conectar com a tabela 'orcamentos_salvos': {e}")