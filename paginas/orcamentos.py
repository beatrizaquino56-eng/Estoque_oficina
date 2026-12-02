import streamlit as st
from supabase import create_client, Client
from fpdf import FPDF
import datetime
import re
import unicodedata

url = st.secrets["supabase_url"]
key = st.secrets["supabase_key"]
supabase: Client = create_client(url, key)

def limpar_latin1(texto):
    if not texto:
        return ""
    # Substitui travessões ou aspas especiais e converte para latin-1 sem quebrar o FPDF
    s = str(texto).replace("—", "-").replace("–", "-").replace("“", '"').replace("”", '"').replace("’", "'")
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

class PDF_Oficina(FPDF):
    def header(self):
        self.set_font("Arial", "B", 16)
        self.cell(0, 8, limpar_latin1("LAUD OFICINA MECANICA"), ln=True, align="C")
        self.set_font("Arial", "", 10)
        self.cell(0, 5, limpar_latin1("Avenida Maria Antonia Camargo De Oliveira, n 3053 - Vila Ferroviaria"), ln=True, align="C")
        self.cell(0, 5, limpar_latin1("Telefone: (16) 98811-2234 | Email: contato@laud.com.br"), ln=True, align="C")
        self.ln(4)
        self.line(10, self.get_y(), 200, self.get_y())
        self.ln(6)

    def footer(self):
        self.set_y(-15)
        self.set_font("Arial", "I", 8)
        self.cell(0, 10, limpar_latin1(f"Pagina {self.page_no()}"), align="C")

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
    pdf.cell(0, 5, limpar_latin1("Autorizo a realizacao dos servicos descritos acima e a aplicacao das pecas listadas."), ln=True, align="C")
    pdf.ln(12)

    pdf.line(45, pdf.get_y(), 165, pdf.get_y())
    pdf.ln(2)
    pdf.set_font("Arial", "B", 10)
    pdf.cell(0, 5, limpar_latin1("Assinatura do Cliente / Responsavel"), ln=True, align="C")

    resultado_pdf = pdf.output(dest="S")
    if isinstance(resultado_pdf, str):
        return resultado_pdf.encode("latin-1", errors="ignore")
    return bytes(resultado_pdf)

def baixar_estoque_orcamento(lista_itens):
    """Desconta do estoque os itens que possuem estoque_id."""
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
# 🖥️ INTERFACE
# ===================================================
st.title("📋 Gerenciador de Orçamentos")
aba_novo, aba_gerenciar = st.tabs(["🆕 Novo Orçamento", "🗂️ Gerenciar Orçamentos Salvos"])

with aba_novo:
    if "itens_orcamento" not in st.session_state:
        st.session_state.itens_orcamento = []

    st.subheader("👤 Informações do Cliente / Parceiro")
    nome_padrao, cpf_padrao, telefone_padrao, veiculo_padrao = "", "", "", ""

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

                cli_sel = st.selectbox("Selecione o registro:", options=clientes_db, format_func=formatar_opcao, key="select_cli_orc")
                if cli_sel:
                    nome_padrao = cli_sel.get("nome_cliente") or ""
                    cpf_padrao = cli_sel.get("documento") or cli_sel.get("cpf") or ""
                    telefone_padrao = cli_sel.get("telefone") or ""
                    v_mod = cli_sel.get("veiculo") or ""
                    v_placa = cli_sel.get("placa") or ""
                    veiculo_padrao = f"{v_mod} - Placa: {v_placa}" if (v_mod and v_placa) else v_mod
        except Exception as e:
            st.error(f"Erro ao carregar clientes: {e}")

    c1, c2 = st.columns(2)
    with c1:
        nome_cliente = st.text_input("Nome ou Razão Social", value=nome_padrao, key="nome_n")
        cpf_cliente = st.text_input("CPF ou CNPJ", value=cpf_padrao, key="cpf_n")
    with c2:
        telefone_cliente = st.text_input("Telefone", value=telefone_padrao, key="tel_n")
        veiculo_cliente = st.text_input("Veículo / Modelo do Câmbio", value=veiculo_padrao, key="vei_n")

    st.divider()
    st.subheader("🛠️ Adicionar Peça do Estoque ou Serviço")

    # Carrega peças do estoque para seleção integrada
    pecas_estoque = []
    try:
        pecas_estoque = supabase.table("estoque").select("*").order("descricao").execute().data or []
    except Exception as e:
        st.warning(f"Não foi possível carregar o estoque agora: {e}")

    fonte_item = st.radio("Origem do item:", ["Peça do Estoque", "Serviço / Item Avulso"], horizontal=True, key="fonte_item_n")

    estoque_id_selecionado = None
    desc_sugerida = ""
    saldo_disponivel = None

    if fonte_item == "Peça do Estoque" and pecas_estoque:
        def fmt_peca(p):
            return f"{p.get('descricao', 'Sem descrição')} | Saldo: {p.get('quantidade', 0)} un | Prat. {p.get('Prateleira', '-')}/{p.get('Fileira', '-')}"

        peca_sel = st.selectbox("Selecione a peça no estoque:", options=pecas_estoque, format_func=fmt_peca, key="sel_peca_n")
        if peca_sel:
            estoque_id_selecionado = peca_sel.get("id")
            desc_sugerida = peca_sel.get("descricao", "")
            saldo_disponivel = int(peca_sel.get("quantidade", 0))
            st.caption(f"Saldo atual em estoque: **{saldo_disponivel} unidade(s)**")

    col_desc, col_qtd, col_val = st.columns([3, 1, 1])
    with col_desc:
        nova_descricao = st.text_input("Descrição da Peça ou Serviço", value=desc_sugerida if fonte_item == "Peça do Estoque" else "", key="desc_n")
    with col_qtd:
        nova_qtd = st.number_input("Quantidade", min_value=1, value=1, step=1, key="qtd_n")
    with col_val:
        novo_valor = st.number_input("Valor Unitário (R$)", min_value=0.0, value=0.0, step=5.0, key="val_n")

    if st.button("➕ Incluir Item na Lista", key="btn_add_n"):
        if not nova_descricao.strip():
            st.warning("Digite uma descrição antes de incluir o item.")
        elif fonte_item == "Peça do Estoque" and saldo_disponivel is not None and nova_qtd > saldo_disponivel:
            st.error(f"Quantidade solicitada ({nova_qtd}) maior que o saldo em estoque ({saldo_disponivel}).")
        else:
            st.session_state.itens_orcamento.append({
                "estoque_id": estoque_id_selecionado if fonte_item == "Peça do Estoque" else None,
                "descricao": nova_descricao.strip(),
                "quantidade": int(nova_qtd),
                "valor_unitario": float(novo_valor),
                "total": float(nova_qtd) * float(novo_valor)
            })
            st.success(f"'{nova_descricao.strip()}' adicionado!")
            st.rerun()

    if st.session_state.itens_orcamento:
        st.subheader("🛒 Itens do Orçamento")
        total_geral_calculado = 0.0
        for idx, item in enumerate(st.session_state.itens_orcamento):
            sub = float(item["quantidade"]) * float(item["valor_unitario"])
            total_geral_calculado += sub
            tag_est = " [Estoque]" if item.get("estoque_id") else " [Serviço/Avulso]"
            c_t, c_rm = st.columns([5, 1])
            c_t.text(f"{item['quantidade']}x - {item['descricao']}{tag_est} - R$ {item['valor_unitario']:.2f} (Total: R$ {sub:.2f})")
            if c_rm.button("✖", key=f"rm_item_n_{idx}"):
                st.session_state.itens_orcamento.pop(idx)
                st.rerun()

        st.markdown(f"### **Valor Total: R$ {total_geral_calculado:.2f}**")
        dar_baixa_ao_salvar = st.checkbox("📉 Dar baixa automática no estoque ao gravar este orçamento", value=True)

        c_salvar, c_pdf = st.columns(2)
        with c_salvar:
            if st.button("💾 Gravar Orçamento", key="btn_salvar_db"):
                if not nome_cliente.strip():
                    st.error("Preencha o Nome ou Razão Social antes de gravar.")
                else:
                    try:
                        # Remove chave auxiliar estoque_id antes de salvar no JSON da OS se preferir manter limpo, mas dando baixa antes
                        if dar_baixa_ao_salvar:
                            baixar_estoque_orcamento(st.session_state.itens_orcamento)

                        itens_limpos = [
                            {
                                "descricao": it["descricao"],
                                "quantidade": it["quantidade"],
                                "valor_unitario": it["valor_unitario"],
                                "total": float(it["quantidade"]) * float(it["valor_unitario"])
                            }
                            for it in st.session_state.itens_orcamento
                        ]

                        dados_orc = {
                            "nome_cliente": nome_cliente.strip(),
                            "cpf_cliente": cpf_cliente.strip() or None,
                            "telefone_cliente": telefone_cliente.strip() or None,
                            "veiculo_cliente": veiculo_cliente.strip() or None,
                            "itens": itens_limpos,
                            "total_geral": total_geral_calculado
                        }
                        supabase.table("orcamentos_salvos").insert(dados_orc).execute()
                        st.session_state.itens_orcamento = []
                        st.success("✔️ Orçamento gravado e estoque atualizado!")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Erro ao gravar orçamento: {e}")

        with c_pdf:
            pdf_bytes = gerar_pdf_orcamento_fpdf(
                nome=nome_cliente,
                telefone=telefone_cliente,
                cpf=cpf_cliente,
                veiculo=veiculo_cliente,
                lista_itens=st.session_state.itens_orcamento,
                total_geral=total_geral_calculado
            )
            st.download_button(
                label="📥 Baixar Ordem de Serviço (PDF)",
                data=pdf_bytes,
                file_name=f"OS_{(nome_cliente or 'Cliente').replace(' ', '_')}_{datetime.date.today()}.pdf",
                mime="application/pdf",
                key="btn_pdf_n"
            )
    else:
        st.info("Adicione pelo menos um item para habilitar salvar ou gerar PDF.")

with aba_gerenciar:
    st.subheader("🗂️ Gerenciar Orçamentos Salvos")
    try:
        orcamentos_db = supabase.table("orcamentos_salvos").select("*").order("id", desc=True).execute().data or []
        if orcamentos_db:
            def fmt_orc(o):
                return f"OS #{o.get('id')} - {o.get('nome_cliente') or 'Sem Nome'} | {o.get('veiculo_cliente') or 'Sem Veículo'} (R$ {float(o.get('total_geral') or 0.0):.2f})"

            orc_sel = st.selectbox("Selecione o orçamento:", options=orcamentos_db, format_func=fmt_orc, key="sel_orc_ger")
            if orc_sel:
                id_orc = orc_sel["id"]
                if st.session_state.get("edit_id") != id_orc:
                    st.session_state.edit_id = id_orc
                    st.session_state.itens_edicao = list(orc_sel.get("itens") or [])

                st.markdown(f"### ⚙️ Editando OS #{id_orc}")
                ec1, ec2 = st.columns(2)
                with ec1:
                    edit_nome = st.text_input("Nome ou Razão Social", value=orc_sel.get("nome_cliente") or "", key="ed_nome_o")
                    edit_cpf = st.text_input("CPF ou CNPJ", value=orc_sel.get("cpf_cliente") or "", key="ed_cpf_o")
                with ec2:
                    edit_tel = st.text_input("Telefone", value=orc_sel.get("telefone_cliente") or "", key="ed_tel_o")
                    edit_vei = st.text_input("Veículo / Modelo do Câmbio", value=orc_sel.get("veiculo_cliente") or "", key="ed_vei_o")

                col_d, col_q, col_v = st.columns([3, 1, 1])
                with col_d:
                    add_d = st.text_input("Novo item (peça ou serviço):", key="add_d_o")
                with col_q:
                    add_q = st.number_input("Qtd:", min_value=1, value=1, step=1, key="add_q_o")
                with col_v:
                    add_v = st.number_input("Valor Unit. (R$):", min_value=0.0, value=0.0, step=5.0, key="add_v_o")

                if st.button("➕ Adicionar Item", key="btn_add_ed_o"):
                    if add_d.strip():
                        st.session_state.itens_edicao.append({
                            "descricao": add_d.strip(),
                            "quantidade": int(add_q),
                            "valor_unitario": float(add_v),
                            "total": float(add_q) * float(add_v)
                        })
                        st.rerun()

                total_ed = 0.0
                for idx, it in enumerate(st.session_state.itens_edicao):
                    sub = float(it.get("quantidade", 1)) * float(it.get("valor_unitario", 0.0))
                    total_ed += sub
                    c_txt, c_del = st.columns([5, 1])
                    c_txt.text(f"- {it.get('quantidade')}x {it.get('descricao')} | R$ {float(it.get('valor_unitario', 0.0)):.2f} (Total: R$ {sub:.2f})")
                    if c_del.button("Remover", key=f"rm_ed_o_{idx}"):
                        st.session_state.itens_edicao.pop(idx)
                        st.rerun()

                st.markdown(f"#### **Novo Total Calculado: R$ {total_ed:.2f}**")
                b_upd, b_del, b_pdf = st.columns(3)

                with b_upd:
                    if st.button("🔄 Salvar Alterações", key="btn_upd_o"):
                        supabase.table("orcamentos_salvos").update({
                            "nome_cliente": edit_nome.strip(),
                            "cpf_cliente": edit_cpf.strip() or None,
                            "telefone_cliente": edit_tel.strip() or None,
                            "veiculo_cliente": edit_vei.strip() or None,
                            "itens": st.session_state.itens_edicao,
                            "total_geral": total_ed
                        }).eq("id", id_orc).execute()
                        st.success("OS atualizada com sucesso!")
                        st.rerun()

                with b_del:
                    if st.button("🗑️ Excluir OS", key="btn_del_o"):
                        supabase.table("orcamentos_salvos").delete().eq("id", id_orc).execute()
                        st.session_state.pop("edit_id", None)
                        st.session_state.pop("itens_edicao", None)
                        st.success("OS excluída!")
                        st.rerun()

                with b_pdf:
                    pdf_ed = gerar_pdf_orcamento_fpdf(
                        nome=edit_nome, telefone=edit_tel, cpf=edit_cpf,
                        veiculo=edit_vei, lista_itens=st.session_state.itens_edicao,
                        total_geral=total_ed
                    )
                    st.download_button(
                        label="📥 Baixar PDF",
                        data=pdf_ed,
                        file_name=f"OS_{id_orc}_atualizada.pdf",
                        mime="application/pdf",
                        key="btn_pdf_ed_o"
                    )
        else:
            st.info("Nenhum orçamento salvo no banco.")
    except Exception as e:
        st.error(f"Erro ao carregar orçamentos: {e}")