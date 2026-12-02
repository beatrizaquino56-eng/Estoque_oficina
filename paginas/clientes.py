import os
import sys
import pandas as pd
import streamlit as st

RAIZ_PROJETO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if RAIZ_PROJETO not in sys.path:
    sys.path.insert(0, RAIZ_PROJETO)

from utils_oficina import (
    apenas_digitos,
    formatar_documento,
    formatar_moeda_br,
    formatar_telefone,
    obter_supabase,
    texto_seguro,
)

supabase = obter_supabase()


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
            nome_c = texto_seguro(c.get("nome_cliente")) or "Sem Nome"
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
            st.session_state["cad_nome_cli"] = texto_seguro(cli_base.get("nome_cliente"))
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
            placa = texto_seguro(placa_input).upper()
            modelo_cambio = ""
        else:
            modelo_cambio = st.text_input(
                "Modelo do Câmbio *",
                placeholder="Ex: AL4 / 09G / ZF 8HP",
                key="cad_cambio_cli",
            )
            veiculo = f"Câmbio: {texto_seguro(modelo_cambio)}" if texto_seguro(modelo_cambio) else ""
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
        nome_limpo = texto_seguro(nome_cliente)
        veiculo_limpo = texto_seguro(veiculo)
        cambio_limpo = texto_seguro(modelo_cambio)
        campo_principal_ok = bool(veiculo_limpo) if tipo_entrada == "Carro" else bool(cambio_limpo)

        if not nome_limpo or dig_doc == "" or not campo_principal_ok:
            st.error(
                "Preencha os campos obrigatórios: Nome ou Razão Social, CPF/CNPJ e Veículo ou Modelo do Câmbio."
            )
        elif len(dig_doc) not in (11, 14):
            st.error("Informe um CPF válido (11 dígitos) ou CNPJ válido (14 dígitos).")
        else:
            registro = {
                "nome_cliente": nome_limpo,
                "cpf": doc_formatado,
                "documento": doc_formatado,
                "tipo_entrada": tipo_entrada,
                "modelo_cambio": cambio_limpo or None,
                "veiculo": veiculo_limpo,
                "placa": placa if tipo_entrada == "Carro" and placa else None,
                "telefone": telefone,
                "data_chegada": str(data_chegada),
                "data_prevista_entrega": str(data_prevista),
                "custo_previsto_reparo": float(custo_previsto),
                "defeito": texto_seguro(defeito),
                "status": "Aguardando Diagnóstico",
            }

            try:
                supabase.table("clientes").insert(registro).execute()
                st.success(f"✔️ Entrada de '{nome_limpo}' salva com sucesso!")
                st.rerun()
            except Exception:
                registro_basico = {
                    "nome_cliente": nome_limpo,
                    "cpf": doc_formatado,
                    "veiculo": veiculo_limpo,
                    "placa": placa if tipo_entrada == "Carro" and placa else "SOMENTE CAMBIO",
                    "telefone": telefone,
                    "data_chegada": str(data_chegada),
                    "data_prevista_entrega": str(data_prevista),
                    "custo_previsto_reparo": float(custo_previsto),
                    "defeito": texto_seguro(defeito),
                    "status": "Aguardando Diagnóstico",
                }
                try:
                    supabase.table("clientes").insert(registro_basico).execute()
                    st.success(f"✔️ Entrada de '{nome_limpo}' salva com sucesso!")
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

            termo = texto_seguro(busca)
            if termo:
                mask = (
                    df.get("nome_cliente", pd.Series(dtype=str))
                    .apply(texto_seguro)
                    .str.contains(termo, case=False, na=False)
                    | df.get("cpf", pd.Series(dtype=str))
                    .apply(texto_seguro)
                    .str.contains(termo, case=False, na=False)
                    | df.get("documento", pd.Series(dtype=str))
                    .apply(texto_seguro)
                    .str.contains(termo, case=False, na=False)
                    | df.get("placa", pd.Series(dtype=str))
                    .apply(texto_seguro)
                    .str.contains(termo, case=False, na=False)
                    | df.get("veiculo", pd.Series(dtype=str))
                    .apply(texto_seguro)
                    .str.contains(termo, case=False, na=False)
                    | df.get("modelo_cambio", pd.Series(dtype=str))
                    .apply(texto_seguro)
                    .str.contains(termo, case=False, na=False)
                )
                df = df[mask]

            if filtro_tipo != "Todos":
                if "tipo_entrada" in df.columns:
                    df = df[df["tipo_entrada"].apply(texto_seguro) == filtro_tipo]
                elif filtro_tipo == "Somente Câmbio":
                    df = df[
                        df.get("veiculo", pd.Series(dtype=str))
                        .apply(texto_seguro)
                        .str.startswith("Câmbio", na=False)
                    ]

            if filtro_status != "Todos" and "status" in df.columns:
                df = df[df["status"].apply(texto_seguro) == filtro_status]

            st.markdown("---")
            if df.empty:
                st.info("Nenhum registro encontrado com os filtros atuais.")
            else:
                for _, row in df.iterrows():
                    reg_id = row["id"]
                    nome_atual = texto_seguro(row.get("nome_cliente"))
                    veiculo_atual = texto_seguro(row.get("veiculo"))
                    placa_atual = texto_seguro(row.get("placa"))
                    defeito_atual = texto_seguro(row.get("defeito"))

                    tipo_atual = texto_seguro(row.get("tipo_entrada")) or (
                        "Somente Câmbio"
                        if veiculo_atual.startswith("Câmbio")
                        else "Carro"
                    )
                    doc_atual = formatar_documento(row.get("documento") or row.get("cpf") or "")
                    tel_atual = formatar_telefone(row.get("telefone") or "")
                    status_atual = texto_seguro(row.get("status")) or "Aguardando Diagnóstico"
                    cor_status = (
                        "🟡"
                        if status_atual == "Aguardando Diagnóstico"
                        else "🔵"
                        if status_atual == "Em Manutenção"
                        else "🟠"
                        if status_atual == "Aguardando Peças"
                        else "🟢"
                    )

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
                                ed_nome = st.text_input("Nome ou Razão Social", value=nome_atual)
                                ed_doc = st.text_input("CPF ou CNPJ", value=doc_atual, max_chars=18)
                                ed_veiculo = st.text_input("Veículo / Modelo do Câmbio", value=veiculo_atual)
                                ed_placa = st.text_input("Placa (apenas Carro)", value=placa_atual)
                            with ec2:
                                ed_tel = st.text_input("Telefone", value=tel_atual)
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
                            ed_defeito = st.text_area("Defeito / Observações", value=defeito_atual)

                            sb1, sb2 = st.columns(2)
                            with sb1:
                                if st.form_submit_button("💾 Salvar Alterações"):
                                    doc_fmt = formatar_documento(ed_doc)
                                    veic_fmt = texto_seguro(ed_veiculo)
                                    placa_fmt = texto_seguro(ed_placa).upper()
                                    payload_edit = {
                                        "nome_cliente": texto_seguro(ed_nome),
                                        "cpf": doc_fmt,
                                        "documento": doc_fmt,
                                        "tipo_entrada": ed_tipo,
                                        "modelo_cambio": veic_fmt if ed_tipo == "Somente Câmbio" else None,
                                        "veiculo": veic_fmt,
                                        "placa": placa_fmt if ed_tipo == "Carro" and placa_fmt else None,
                                        "telefone": formatar_telefone(ed_tel),
                                        "custo_previsto_reparo": float(ed_custo),
                                        "defeito": texto_seguro(ed_defeito),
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

                    else:
                        titulo_exp = f"{cor_status} [{tipo_atual}] {veiculo_atual}"
                        if tipo_atual == "Carro" and placa_atual:
                            titulo_exp += f" — Placa: {placa_atual}"
                        titulo_exp += f" ({nome_atual})"

                        with st.expander(titulo_exp, expanded=False):
                            st.markdown(
                                f"**👤 Cliente / Razão Social:** {nome_atual} | "
                                f"**🆔 CPF/CNPJ:** `{doc_atual or 'Não informado'}` | "
                                f"**📞 Tel:** {tel_atual or 'Não informado'}"
                            )
                            custo_val = float(row.get("custo_previsto_reparo") or 0.0)
                            st.markdown(
                                f"**🔧 Tipo:** `{tipo_atual}` | "
                                f"**💰 Custo Previsto:** `{formatar_moeda_br(custo_val)}` | "
                                f"**📌 Status:** `{status_atual}`"
                            )
                            st.markdown(f"**🛠️ Defeito / Observações:** {defeito_atual or 'Não informado'}")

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