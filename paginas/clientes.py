import streamlit as st
import pandas as pd
import re
from supabase import create_client, Client

# ==========================================
# 🔌 CONEXÃO COM SUPABASE
# ==========================================
url = st.secrets["supabase_url"]
key = st.secrets["supabase_key"]
supabase: Client = create_client(url, key)


# ==========================================
# 🛠️ FUNÇÕES DE FORMATAÇÃO (CPF/CNPJ/TEL)
# ==========================================
def apenas_digitos(valor):
    return re.sub(r"\D", "", str(valor or ""))


def formatar_documento(valor):
    dig = apenas_digitos(valor)
    if len(dig) == 11:
        return f"{dig[:3]}.{dig[3:6]}.{dig[6:9]}-{dig[9:]}"
    elif len(dig) == 14:
        return f"{dig[:2]}.{dig[2:5]}.{dig[5:8]}/{dig[8:12]}-{dig[12:]}"
    return (valor or "").strip()


def formatar_telefone(num):
    dig = apenas_digitos(num)
    if len(dig) == 11:
        return f"({dig[:2]}) {dig[2:7]}-{dig[7:]}"
    elif len(dig) == 10:
        return f"({dig[:2]}) {dig[2:6]}-{dig[6:]}"
    return (num or "").strip()


def buscar_clientes_cadastrados():
    resp = supabase.table("clientes").select("*").order("id", desc=True).execute()
    return resp.data or []


if "id_editar_cliente" not in st.session_state:
    st.session_state.id_editar_cliente = None

for chave_padrao in ["cad_nome_cli", "cad_doc_cli", "cad_tel_cli"]:
    if chave_padrao not in st.session_state:
        st.session_state[chave_padrao] = ""

if "ultimo_cli_base_id" not in st.session_state:
    st.session_state.ultimo_cli_base_id = None


# ==========================================
# 🖥️ INTERFACE
# ==========================================
st.title("👥 Gerenciamento de Clientes e Entradas")
st.write("Controle de clientes/oficinas parceiras, veículos e câmbios recebidos.")

aba_cad, aba_patio = st.tabs(["📝 Nova Entrada / Cliente", "📋 Carros e Câmbios no Pátio"])

# ------------------------------------------
# ABA 1: CADASTRO E NOVA ENTRADA
# ------------------------------------------
with aba_cad:
    st.subheader("🆕 Registrar Entrada de Carro ou Câmbio")

    clientes_db = buscar_clientes_cadastrados()
    usar_existente = st.checkbox(
        "🔁 Usar dados de um cliente ou oficina já cadastrada (novo registro)",
        value=False,
        key="chk_usar_existente_cli",
    )

    if usar_existente and clientes_db:
        opcoes_map = {}
        for c in clientes_db:
            nome_c = c.get("nome_cliente") or "Sem Nome"
            doc_c = formatar_documento(c.get("documento") or c.get("cpf") or "")
            chave = f"{nome_c} — {doc_c}" if doc_c else f"{nome_c} (ID #{c.get('id')})"
            if chave not in opcoes_map:
                opcoes_map[chave] = c

        escolha_cli = st.selectbox(
            "Selecione o Cliente / Oficina já salva:",
            list(opcoes_map.keys()),
            key="sel_cli_existente",
        )
        cli_base = opcoes_map[escolha_cli]
        base_id = cli_base.get("id")

        if st.session_state.ultimo_cli_base_id != base_id:
            st.session_state.ultimo_cli_base_id = base_id
            st.session_state["cad_nome_cli"] = cli_base.get("nome_cliente") or ""
            st.session_state["cad_doc_cli"] = formatar_documento(
                cli_base.get("documento") or cli_base.get("cpf") or ""
            )
            st.session_state["cad_tel_cli"] = formatar_telefone(cli_base.get("telefone") or "")
    else:
        if st.session_state.ultimo_cli_base_id is not None:
            st.session_state.ultimo_cli_base_id = None

    tipo_entrada = st.radio(
        "O que chegou na oficina?",
        ["Carro", "Somente Câmbio"],
        horizontal=True,
        key="tipo_entrada_novo",
    )

    col1, col2 = st.columns(2)
    with col1:
        nome_cliente = st.text_input(
            "Nome ou Razão Social *",
            placeholder="Ex: João Silva ou Oficina Mecânica Paulista Ltda",
            key="cad_nome_cli",
        )
        doc_input = st.text_input(
            "CPF ou CNPJ *",
            placeholder="CPF (11 dígitos) ou CNPJ (14 dígitos)",
            max_chars=18,
            key="cad_doc_cli",
        )
        doc_formatado = formatar_documento(doc_input)

        if tipo_entrada == "Carro":
            veiculo = st.text_input(
                "Veículo (Modelo / Ano) *",
                placeholder="Ex: Gol G6 2014",
                key="cad_veiculo_cli",
            )
            placa_input = st.text_input(
                "Placa do Carro",
                placeholder="Ex: ABC1D23",
                key="cad_placa_cli",
            )
            placa = placa_input.upper().strip()
            modelo_cambio = ""
        else:
            modelo_cambio = st.text_input(
                "Modelo do Câmbio *",
                placeholder="Ex: AL4 / 09G / ZF 8HP",
                key="cad_cambio_cli",
            )
            veiculo = f"Câmbio: {modelo_cambio}".strip() if modelo_cambio.strip() else ""
            placa = ""

    with col2:
        telefone_input = st.text_input(
            "Telefone / WhatsApp (com DDD)",
            placeholder="Ex: 16999999999",
            key="cad_tel_cli",
        )
        telefone = formatar_telefone(telefone_input)

        custo_previsto = st.number_input(
            "Custo Previsto do Reparo (R$)",
            min_value=0.0,
            value=0.0,
            step=50.0,
            key="cad_custo_cli",
        )
        data_chegada = st.date_input(
            "Data de Entrada",
            value=pd.Timestamp.now().date(),
            format="DD/MM/YYYY",
            key="cad_dt_chegada",
        )
        data_prevista = st.date_input(
            "Data Prevista de Entrega",
            value=pd.Timestamp.now().date(),
            format="DD/MM/YYYY",
            key="cad_dt_prevista",
        )

    defeito = st.text_area(
        "Defeito Relatado / Observações",
        placeholder="Ex: Patinando na 3ª marcha, tranco na troca, vazamento...",
        key="cad_defeito_cli",
    )

    if st.button("💾 Gravar Entrada", key="btn_gravar_entrada"):
        dig_doc = apenas_digitos(doc_input)
        campo_principal_ok = (
            bool(veiculo.strip()) if tipo_entrada == "Carro" else bool(modelo_cambio.strip())
        )

        if not nome_cliente.strip() or dig_doc == "" or not campo_principal_ok:
            st.error(
                "Preencha os campos obrigatórios: Nome ou Razão Social, CPF/CNPJ e Veículo ou Modelo do Câmbio."
            )
        elif len(dig_doc) not in (11, 14):
            st.error("Informe um CPF válido (11 dígitos) ou CNPJ válido (14 dígitos).")
        else:
            registro = {
                "nome_cliente": nome_cliente.strip(),
                "cpf": doc_formatado,
                "documento": doc_formatado,
                "tipo_entrada": tipo_entrada,
                "modelo_cambio": modelo_cambio.strip() if modelo_cambio.strip() else None,
                "veiculo": veiculo.strip(),
                "placa": placa if tipo_entrada == "Carro" and placa else None,
                "telefone": telefone,
                "data_chegada": str(data_chegada),
                "data_prevista_entrega": str(data_prevista),
                "custo_previsto_reparo": float(custo_previsto),
                "defeito": defeito.strip(),
                "status": "Aguardando Diagnóstico",
            }

            try:
                supabase.table("clientes").insert(registro).execute()
                st.success(f"✔️ Entrada de '{nome_cliente.strip()}' salva com sucesso!")
                st.rerun()
            except Exception:
                registro_basico = {
                    "nome_cliente": nome_cliente.strip(),
                    "cpf": doc_formatado,
                    "veiculo": veiculo.strip(),
                    "placa": placa if tipo_entrada == "Carro" and placa else "SOMENTE CAMBIO",
                    "telefone": telefone,
                    "data_chegada": str(data_chegada),
                    "data_prevista_entrega": str(data_prevista),
                    "custo_previsto_reparo": float(custo_previsto),
                    "defeito": defeito.strip(),
                    "status": "Aguardando Diagnóstico",
                }
                try:
                    supabase.table("clientes").insert(registro_basico).execute()
                    st.success(f"✔️ Entrada de '{nome_cliente.strip()}' salva com sucesso!")
                    st.rerun()
                except Exception as e2:
                    st.error(f"Erro ao salvar no Supabase: {e2}")

# ------------------------------------------
# ABA 2: CONSULTAR, EDITAR E GERENCIAR
# ------------------------------------------
with aba_patio:
    st.subheader("📋 Registros Salvos (Carros e Câmbios)")

    try:
        dados_lista = buscar_clientes_cadastrados()
        df = pd.DataFrame(dados_lista)

        if not df.empty:
            c_b1, c_b2, c_b3 = st.columns([2, 1, 1])
            with c_b1:
                busca = st.text_input(
                    "🔍 Buscar por Nome/Razão Social, CPF/CNPJ, Placa ou Câmbio:",
                    key="busca_cli",
                )
            with c_b2:
                filtro_tipo = st.selectbox("Tipo:", ["Todos", "Carro", "Somente Câmbio"], key="filtro_tipo_cli")
            with c_b3:
                filtro_status = st.selectbox(
                    "Status:",
                    ["Todos", "Aguardando Diagnóstico", "Em Manutenção", "Aguardando Peças", "Pronto / Retirada"],
                    key="filtro_status_cli",
                )

            if busca:
                termo = busca.strip()
                mask = (
                    df.get("nome_cliente", pd.Series(dtype=str))
                    .astype(str)
                    .str.contains(termo, case=False, na=False)
                    | df.get("cpf", pd.Series(dtype=str))
                    .astype(str)
                    .str.contains(termo, case=False, na=False)
                    | df.get("documento", pd.Series(dtype=str))
                    .astype(str)
                    .str.contains(termo, case=False, na=False)
                    | df.get("placa", pd.Series(dtype=str))
                    .astype(str)
                    .str.contains(termo, case=False, na=False)
                    | df.get("veiculo", pd.Series(dtype=str))
                    .astype(str)
                    .str.contains(termo, case=False, na=False)
                    | df.get("modelo_cambio", pd.Series(dtype=str))
                    .astype(str)
                    .str.contains(termo, case=False, na=False)
                )
                df = df[mask]

            if filtro_tipo != "Todos":
                if "tipo_entrada" in df.columns:
                    df = df[df["tipo_entrada"] == filtro_tipo]
                elif filtro_tipo == "Somente Câmbio":
                    df = df[
                        df.get("veiculo", pd.Series(dtype=str))
                        .astype(str)
                        .str.startswith("Câmbio", na=False)
                    ]

            if filtro_status != "Todos" and "status" in df.columns:
                df = df[df["status"] == filtro_status]

            st.markdown("---")
            if df.empty:
                st.info("Nenhum registro encontrado com os filtros atuais.")
            else:
                for _, row in df.iterrows():
                    reg_id = row["id"]
                    tipo_atual = row.get("tipo_entrada") or (
                        "Somente Câmbio"
                        if str(row.get("veiculo", "")).startswith("Câmbio")
                        else "Carro"
                    )
                    doc_atual = formatar_documento(row.get("documento") or row.get("cpf") or "")
                    status_atual = row.get("status") or "Aguardando Diagnóstico"
                    cor_status = (
                        "🟡"
                        if status_atual == "Aguardando Diagnóstico"
                        else "🔵"
                        if status_atual == "Em Manutenção"
                        else "🟠"
                        if status_atual == "Aguardando Peças"
                        else "🟢"
                    )

                    # MODO EDIÇÃO
                    if st.session_state.id_editar_cliente == reg_id:
                        st.markdown(f"### ✏️ Editando Registro #{reg_id}")
                        with st.form(f"form_edit_cli_{reg_id}"):
                            ed_tipo = st.selectbox(
                                "Tipo de Entrada",
                                ["Carro", "Somente Câmbio"],
                                index=0 if tipo_atual == "Carro" else 1,
                            )
                            ec1, ec2 = st.columns(2)
                            with ec1:
                                ed_nome = st.text_input(
                                    "Nome ou Razão Social",
                                    value=row.get("nome_cliente", ""),
                                )
                                ed_doc = st.text_input(
                                    "CPF ou CNPJ",
                                    value=doc_atual,
                                    max_chars=18,
                                )
                                ed_veiculo = st.text_input(
                                    "Veículo / Modelo do Câmbio",
                                    value=row.get("veiculo", ""),
                                )
                                ed_placa = st.text_input(
                                    "Placa (apenas Carro)",
                                    value=row.get("placa") or "",
                                )
                            with ec2:
                                ed_tel = st.text_input("Telefone", value=row.get("telefone") or "")
                                ed_custo = st.number_input(
                                    "Custo Previsto (R$)",
                                    min_value=0.0,
                                    value=float(row.get("custo_previsto_reparo") or 0.0),
                                    step=50.0,
                                )
                                lista_st = [
                                    "Aguardando Diagnóstico",
                                    "Em Manutenção",
                                    "Aguardando Peças",
                                    "Pronto / Retirada",
                                ]
                                ed_status = st.selectbox(
                                    "Status",
                                    lista_st,
                                    index=lista_st.index(status_atual) if status_atual in lista_st else 0,
                                )
                            ed_defeito = st.text_area(
                                "Defeito / Observações",
                                value=row.get("defeito") or "",
                            )

                            sb1, sb2 = st.columns(2)
                            with sb1:
                                if st.form_submit_button("💾 Salvar Alterações"):
                                    doc_fmt = formatar_documento(ed_doc)
                                    payload_edit = {
                                        "nome_cliente": ed_nome.strip(),
                                        "cpf": doc_fmt,
                                        "documento": doc_fmt,
                                        "tipo_entrada": ed_tipo,
                                        "modelo_cambio": ed_veiculo.strip() if ed_tipo == "Somente Câmbio" else None,
                                        "veiculo": ed_veiculo.strip(),
                                        "placa": ed_placa.upper().strip() if ed_tipo == "Carro" and ed_placa else None,
                                        "telefone": formatar_telefone(ed_tel),
                                        "custo_previsto_reparo": float(ed_custo),
                                        "defeito": ed_defeito.strip(),
                                        "status": ed_status,
                                    }
                                    try:
                                        supabase.table("clientes").update(payload_edit).eq("id", reg_id).execute()
                                    except Exception:
                                        payload_edit.pop("documento", None)
                                        payload_edit.pop("tipo_entrada", None)
                                        payload_edit.pop("modelo_cambio", None)
                                        supabase.table("clientes").update(payload_edit).eq("id", reg_id).execute()

                                    st.session_state.id_editar_cliente = None
                                    st.success("Registro atualizado!")
                                    st.rerun()
                            with sb2:
                                if st.form_submit_button("❌ Cancelar"):
                                    st.session_state.id_editar_cliente = None
                                    st.rerun()
                        st.markdown("---")

                    # MODO VISUALIZAÇÃO
                    else:
                        titulo_exp = f"{cor_status} [{tipo_atual}] {row.get('veiculo', '')}"
                        if tipo_atual == "Carro" and row.get("placa"):
                            titulo_exp += f" — Placa: {row.get('placa')}"
                        titulo_exp += f" ({row.get('nome_cliente', '')})"

                        with st.expander(titulo_exp, expanded=False):
                            st.markdown(
                                f"**👤 Cliente / Razão Social:** {row.get('nome_cliente', '')} | "
                                f"**🆔 CPF/CNPJ:** `{doc_atual or 'Não informado'}` | "
                                f"**📞 Tel:** {row.get('telefone') or 'Não informado'}"
                            )
                            custo_val = float(row.get("custo_previsto_reparo") or 0.0)
                            st.markdown(
                                f"**🔧 Tipo:** `{tipo_atual}` | "
                                f"**💰 Custo Previsto:** `R$ {custo_val:.2f}` | "
                                f"**📌 Status:** `{status_atual}`"
                            )
                            st.markdown(f"**🛠️ Defeito / Observações:** {row.get('defeito') or 'Não informado'}")

                            b1, b2, b3 = st.columns([1, 1, 4])
                            with b1:
                                if st.button("✏️ Editar", key=f"btn_edit_cli_{reg_id}"):
                                    st.session_state.id_editar_cliente = reg_id
                                    st.rerun()
                            with b2:
                                if st.button("🗑️ Excluir", key=f"btn_del_cli_{reg_id}"):
                                    supabase.table("clientes").delete().eq("id", reg_id).execute()
                                    st.success("Registro excluído!")
                                    st.rerun()
        else:
            st.info("Nenhum cliente ou entrada cadastrada até o momento.")
    except Exception as e:
        st.error(f"Erro ao carregar registros: {e}")