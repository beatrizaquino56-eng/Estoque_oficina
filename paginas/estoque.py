import streamlit as st
import pandas as pd
from supabase import create_client, Client

# ==========================================
# 🔌 CONEXÃO COM SUPABASE
# ==========================================
url = st.secrets["supabase_url"]
key = st.secrets["supabase_key"]
supabase: Client = create_client(url, key)

# ==========================================
# 📍 OPÇÕES DE LOCALIZAÇÃO FÍSICA
# ==========================================
lista_prateleiras = [chr(i) for i in range(ord("A"), ord("T") + 1)]
lista_fileiras = list(range(1, 10))

if "id_editar_estoque" not in st.session_state:
    st.session_state.id_editar_estoque = -1


def badge_quantidade(qtd):
    qtd_int = int(qtd or 0)
    if qtd_int <= 0:
        return "🔴 Sem estoque (0 un)"
    elif qtd_int <= 2:
        return f"🟠 Estoque baixo ({qtd_int} un)"
    return f"🟢 {qtd_int} un"


# ==========================================
# 🖥️ INTERFACE
# ==========================================
st.title("📦 Controle de Estoque")
st.header("📋 Gerenciamento de Peças e Componentes")

aba_consulta, aba_cadastro = st.tabs(["🔍 Consultar e Gerenciar", "➕ Cadastrar Nova Peça"])

# ------------------------------------------
# ABA 1: CONSULTAR, EDITAR E EXCLUIR
# ------------------------------------------
with aba_consulta:
    st.subheader("🔎 Painel Geral do Estoque")

    col_b1, col_b2, col_b3, col_b4 = st.columns([2, 1, 1, 1])
    with col_b1:
        busca_nome = st.text_input(
            "Buscar por descrição, código original ou marca:",
            placeholder="Ex: Filtro do Câmbio ZF",
            key="busca_est_nome",
        )
    with col_b2:
        filtro_prateleira = st.selectbox(
            "Prateleira:",
            ["Todas"] + lista_prateleiras,
            key="filtro_est_prat",
        )
    with col_b3:
        filtro_fileira = st.selectbox(
            "Fileira:",
            ["Todas"] + [str(f) for f in lista_fileiras],
            key="filtro_est_fil",
        )
    with col_b4:
        filtro_saldo = st.selectbox(
            "Disponibilidade:",
            ["Todos", "Disponíveis (> 0)", "Baixo (1 a 2)", "Zerados (0)"],
            key="filtro_est_saldo",
        )

    try:
        resposta = supabase.table("estoque").select("*").order("descricao").execute()
        dados_estoque = resposta.data or []

        if dados_estoque:
            df = pd.DataFrame(dados_estoque)

            if busca_nome:
                termo = busca_nome.strip()
                mask = (
                    df.get("descricao", pd.Series(dtype=str))
                    .astype(str)
                    .str.contains(termo, case=False, na=False)
                    | df.get("codigo_original", pd.Series(dtype=str))
                    .astype(str)
                    .str.contains(termo, case=False, na=False)
                    | df.get("marca", pd.Series(dtype=str))
                    .astype(str)
                    .str.contains(termo, case=False, na=False)
                )
                df = df[mask]

            if filtro_prateleira != "Todas" and "Prateleira" in df.columns:
                df = df[df["Prateleira"] == filtro_prateleira]

            if filtro_fileira != "Todas" and "Fileira" in df.columns:
                df = df[df["Fileira"] == int(filtro_fileira)]

            if "quantidade" in df.columns and filtro_saldo != "Todos":
                qtd_serie = pd.to_numeric(df["quantidade"], errors="coerce").fillna(0).astype(int)
                if filtro_saldo == "Disponíveis (> 0)":
                    df = df[qtd_serie > 0]
                elif filtro_saldo == "Baixo (1 a 2)":
                    df = df[(qtd_serie >= 1) & (qtd_serie <= 2)]
                elif filtro_saldo == "Zerados (0)":
                    df = df[qtd_serie <= 0]

            if not df.empty:
                st.markdown(f"**Peças encontradas:** {len(df)}")
                st.markdown("---")

                for _, item in df.iterrows():
                    item_id = item["id"]
                    qtd_atual = int(item.get("quantidade") or 0)

                    # MODO EDIÇÃO
                    if st.session_state.id_editar_estoque == item_id:
                        st.markdown(f"#### 📝 Alterando Dados: {item.get('descricao', '')}")
                        with st.form(f"form_edicao_{item_id}"):
                            edit_desc = st.text_input(
                                "Descrição da Peça:",
                                value=item.get("descricao") or "",
                            )

                            c_ed1, c_ed2, c_ed3 = st.columns(3)
                            with c_ed1:
                                edit_cod = st.text_input(
                                    "Código Original:",
                                    value=item.get("codigo_original") or "",
                                )
                            with c_ed2:
                                edit_marca = st.text_input(
                                    "Marca:",
                                    value=item.get("marca") or "",
                                )
                            with c_ed3:
                                edit_ncm = st.text_input(
                                    "NCM:",
                                    value=item.get("ncm") or "",
                                    max_chars=8,
                                )

                            c_ed4, c_ed5 = st.columns(2)
                            with c_ed4:
                                edit_qtd = st.number_input(
                                    "Quantidade:",
                                    min_value=0,
                                    value=qtd_atual,
                                    step=1,
                                )
                            with c_ed5:
                                prat_val = item.get("Prateleira")
                                fil_val = item.get("Fileira")
                                idx_prat = (
                                    lista_prateleiras.index(prat_val)
                                    if prat_val in lista_prateleiras
                                    else 0
                                )
                                try:
                                    fil_int = int(fil_val)
                                except (TypeError, ValueError):
                                    fil_int = lista_fileiras[0]
                                idx_fil = (
                                    lista_fileiras.index(fil_int)
                                    if fil_int in lista_fileiras
                                    else 0
                                )

                                col_p, col_f = st.columns(2)
                                edit_prat = col_p.selectbox(
                                    "Prat.:",
                                    lista_prateleiras,
                                    index=idx_prat,
                                    key=f"p_{item_id}",
                                )
                                edit_fil = col_f.selectbox(
                                    "Fil.:",
                                    lista_fileiras,
                                    index=idx_fil,
                                    key=f"f_{item_id}",
                                )

                            c_b_ed1, c_b_ed2 = st.columns(2)
                            with c_b_ed1:
                                if st.form_submit_button("💾 Salvar Alterações"):
                                    if not edit_desc.strip():
                                        st.error("A descrição não pode ser vazia.")
                                    else:
                                        supabase.table("estoque").update(
                                            {
                                                "descricao": edit_desc.strip(),
                                                "codigo_original": edit_cod.strip(),
                                                "marca": edit_marca.strip(),
                                                "ncm": edit_ncm.strip(),
                                                "quantidade": int(edit_qtd),
                                                "Prateleira": edit_prat,
                                                "Fileira": int(edit_fil),
                                            }
                                        ).eq("id", item_id).execute()
                                        st.session_state.id_editar_estoque = -1
                                        st.success("Item atualizado com sucesso!")
                                        st.rerun()
                            with c_b_ed2:
                                if st.form_submit_button("❌ Cancelar"):
                                    st.session_state.id_editar_estoque = -1
                                    st.rerun()
                        st.markdown("---")

                    # MODO VISUALIZAÇÃO
                    else:
                        titulo_peca = (
                            f"📦 {item.get('descricao', 'Sem descrição')} — {badge_quantidade(qtd_atual)}"
                        )
                        with st.expander(titulo_peca, expanded=False):
                            col_info1, col_info2 = st.columns(2)
                            with col_info1:
                                st.markdown(
                                    f"**🔢 Código Original:** {item.get('codigo_original') or 'Não Informado'}"
                                )
                                st.markdown(
                                    f"**🏷️ Marca:** {item.get('marca') or 'Não Informada'}"
                                )
                            with col_info2:
                                st.markdown(
                                    f"**📑 NCM:** {item.get('ncm') or 'Não Cadastrado'}"
                                )
                                st.markdown(
                                    f"**📍 Localização:** Prateleira {item.get('Prateleira') or '-'}, "
                                    f"Fileira {item.get('Fileira') or '-'}"
                                )

                            c_btn1, c_btn2, c_btn3 = st.columns([1, 1, 6])
                            with c_btn1:
                                if st.button("📝 Editar", key=f"btn_ed_{item_id}"):
                                    st.session_state.id_editar_estoque = item_id
                                    st.rerun()
                            with c_btn2:
                                if st.button("❌ Excluir Peça", key=f"btn_del_{item_id}"):
                                    supabase.table("estoque").delete().eq("id", item_id).execute()
                                    st.success("Peça removida com sucesso!")
                                    st.rerun()
            else:
                st.info("Nenhuma peça corresponde aos filtros aplicados.")
        else:
            st.info("Nenhuma peça cadastrada no estoque até o momento.")

    except Exception as e:
        st.error(f"Erro ao carregar dados do Supabase: {e}")

# ------------------------------------------
# ABA 2: CADASTRO DE NOVA PEÇA
# ------------------------------------------
with aba_cadastro:
    st.subheader("🚀 Inserir Novo Item no Estoque")

    with st.form("form_cadastro_estoque", clear_on_submit=True):
        descricao = st.text_input(
            "Descrição / Nome da Peça:",
            placeholder="Ex: Filtro do Câmbio Automático ZF 8HP",
        )

        col_cad1, col_cad2, col_cad3 = st.columns(3)
        with col_cad1:
            codigo_original = st.text_input(
                "Código Original:",
                placeholder="Ex: 0501218105",
            )
        with col_cad2:
            marca = st.text_input(
                "Marca da Peça:",
                placeholder="Ex: ZF / Fram",
            )
        with col_cad3:
            ncm_peca = st.text_input(
                "NCM (8 dígitos):",
                placeholder="Ex: 87082999",
                max_chars=8,
            )

        col_cad4, col_cad5 = st.columns(2)
        with col_cad4:
            quantidade = st.number_input("Quantidade Inicial:", min_value=0, value=1, step=1)
        with col_cad5:
            st.markdown("##### 📍 Localização Física")
            col_loc1, col_loc2 = st.columns(2)
            with col_loc1:
                prateleira_selecionada = st.selectbox(
                    "Prateleira:",
                    lista_prateleiras,
                    key="cad_prat",
                )
            with col_loc2:
                fileira_selecionada = st.selectbox(
                    "Fileira:",
                    lista_fileiras,
                    key="cad_fil",
                )

        botao_salvar = st.form_submit_button("💾 Salvar no Sistema")

        if botao_salvar:
            if not descricao.strip():
                st.error("❌ Erro: Por favor, informe a descrição da peça antes de salvar!")
            else:
                dados_peca = {
                    "descricao": descricao.strip(),
                    "codigo_original": codigo_original.strip(),
                    "marca": marca.strip(),
                    "ncm": ncm_peca.strip(),
                    "quantidade": int(quantidade),
                    "Prateleira": prateleira_selecionada,
                    "Fileira": int(fileira_selecionada),
                }

                try:
                    supabase.table("estoque").insert(dados_peca).execute()
                    st.success(f"✔️ '{descricao.strip()}' cadastrado com sucesso!")
                except Exception as e:
                    st.error(f"Erro ao salvar no banco de dados: {e}")